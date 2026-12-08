#!/usr/bin/env python3
"""OnTheSpot iPod helper for macOS.

Runs on the Mac the iPod is plugged into and fetches songs that the OnTheSpot web UI
(running anywhere: a Pi, an Unraid server, ...) has queued with "Send to iPod":

  * iPods running Apple's firmware: the song is added to a Music playlist and, when the iPod
    is set to "Manually manage music", copied straight onto it. Music works in the background.
  * iPods running Rockbox: the file is simply copied into the iPod's Music folder.

Only needs the Python that ships with macOS. Usage:

    python3 onthespot-ipod-agent.py --server http://192.168.1.116:5000 --install

--install sets it up to start at login (a LaunchAgent); --uninstall removes it.
This file is also imported by OnTheSpot itself for its Mac-only Music.app helpers, so it
must not import anything from the onthespot package.
"""
import argparse
import http.cookiejar
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

AGENT_VERSION = 6


# macOS waits 5 seconds for an IPv6 answer when it looks up a .local name (like alfred.local),
# which made every request to the server that slow. Ask for IPv4 first and remember the answer.
_getaddrinfo = socket.getaddrinfo
_resolved = {}


def _cached_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    key = (host, port, family, type, proto, flags)
    hit = _resolved.get(key)
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    result = None
    if family == 0 and isinstance(host, str) and host.lower().rstrip('.').endswith('.local'):
        try:
            result = _getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
        except socket.gaierror:
            pass
    if result is None:
        result = _getaddrinfo(host, port, family, type, proto, flags)
    _resolved[key] = (time.time(), result)
    return result


socket.getaddrinfo = _cached_getaddrinfo
NON_DEVICE_KINDS = ('library', 'radio', 'cd', 'store', 'apple music', 'shared')
LABEL = 'com.onthespot.ipod-agent'
SUPPORT_DIR = os.path.expanduser('~/Library/Application Support/OnTheSpot')
LOG_PATH = os.path.expanduser('~/Library/Logs/onthespot-ipod-agent.log')
# OnTheSpot's playlists live in this folder in Music, so Finder can sync them all with one tick.
MUSIC_FOLDER = 'OnTheSpot'


def log(message):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}", flush=True)


# ---------------------------------------------------------------- Music.app (shared with OnTheSpot)

def osascript(script, *args, timeout=120):
    result = subprocess.run(['osascript', '-e', script, *args], capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or 'osascript failed')
    return result.stdout.strip()


def music_app_running():
    if sys.platform != 'darwin':
        return False
    return subprocess.run(['pgrep', '-x', 'Music'], capture_output=True).returncode == 0


LIST_SOURCES = '''
tell application "Music"
    set out to ""
    repeat with s in sources
        set out to out & (name of s) & tab & ((kind of s) as text) & linefeed
    end repeat
    return out
end tell
'''

ADD_TO_MUSIC = '''
on run argv
    set theFile to POSIX file (item 1 of argv)
    set playlistName to item 2 of argv
    set isAudiobook to (item 3 of argv) is "1"
    set folderPath to item 4 of argv
    tell application "Music"
        -- Songs are filed in folders, such as OnTheSpot/Albie. Only playlists in that folder
        -- count, so one of yours with the same name elsewhere in Music is never touched.
        set theFolder to missing value
        set outerFolder to missing value
        if folderPath is not "" then
            set AppleScript's text item delimiters to "/"
            set parts to text items of folderPath
            set AppleScript's text item delimiters to ""
            repeat with part in parts
                set part to part as text
                set found to my childOf(theFolder, part, true)
                if found is missing value then
                    if theFolder is missing value then
                        set found to make new folder playlist with properties {name:part}
                    else
                        set found to make new folder playlist at theFolder with properties {name:part}
                    end if
                end if
                set outerFolder to theFolder
                set theFolder to found
            end repeat
        end if
        set thePlaylist to my childOf(theFolder, playlistName, false)
        if thePlaylist is missing value and outerFolder is not missing value then
            -- Earlier versions kept every playlist straight in OnTheSpot: move it into its folder.
            set oldPlaylist to my childOf(outerFolder, playlistName, false)
            if oldPlaylist is not missing value then
                move oldPlaylist to theFolder
                set thePlaylist to my childOf(theFolder, playlistName, false)
            end if
        end if
        if thePlaylist is missing value then
            if theFolder is missing value then
                set thePlaylist to make new user playlist with properties {name:playlistName}
            else
                set thePlaylist to make new user playlist at theFolder with properties {name:playlistName}
            end if
        end if
        -- A big file can take Music a while to import, and until then `add` may give nothing
        -- back. Adding the same file again just returns the track, so keep asking.
        set newTrack to missing value
        repeat with attempt from 1 to 30
            try
                set newTrack to (add theFile)
                set newID to persistent ID of newTrack
                exit repeat
            on error
                set newTrack to missing value
                delay 2
            end try
        end repeat
        if newTrack is missing value then error "Music didn't finish importing the file. Try sending it again."
        -- Sending a song again mustn't list it twice in the playlist.
        if (count of (every track of thePlaylist whose persistent ID is newID)) is 0 then
            duplicate newTrack to thePlaylist
        end if
        if isAudiobook then
            -- Music can't mark tracks as audiobooks any more; this gets the iPod to resume
            -- where you left off and keeps chapters out of shuffle.
            -- Music refuses changes (File permission error) while it is still reading a big file.
            set marked to false
            repeat with attempt from 1 to 30
                try
                    set bookmarkable of newTrack to true
                    set shufflable of newTrack to false
                    set genre of newTrack to "Audiobook"
                    set marked to true
                    exit repeat
                on error
                    delay 2
                end try
            end repeat
            if not marked then return newID & tab & "unmarked"
        end if
        return newID
    end tell
end run

-- The playlist (or folder) called theName directly inside parentFolder (missing value: the top level).
on childOf(parentFolder, theName, wantFolder)
    tell application "Music"
        if wantFolder then
            set candidates to (every folder playlist whose name is theName)
        else
            set candidates to (every user playlist whose name is theName and special kind is none and smart is false)
        end if
        repeat with candidate in candidates
            set candidate to contents of candidate
            try
                set theParent to parent of candidate
                if parentFolder is not missing value then
                    if persistent ID of theParent is persistent ID of parentFolder then return candidate
                end if
            on error
                if parentFolder is missing value then return candidate
            end try
        end repeat
        return missing value
    end tell
end childOf
'''

COPY_TO_DEVICE = '''
on run argv
    set trackID to item 1 of argv
    set deviceName to item 2 of argv
    set playlistName to item 3 of argv
    tell application "Music"
        set theTrack to (first track of library playlist 1 whose persistent ID is trackID)
        set theDevice to source deviceName
        set tName to name of theTrack
        set tArtist to artist of theTrack
        set tAlbum to album of theTrack
        -- Don't put a second copy on the iPod if it already has this song.
        set existing to (every track of library playlist 1 of theDevice whose name is tName and artist is tArtist and album is tAlbum)
        if (count of existing) is 0 then
            set deviceTrack to duplicate theTrack to library playlist 1 of theDevice
            set outcome to "copied"
        else
            set deviceTrack to item 1 of existing
            set outcome to "already there"
        end if
        if playlistName is not "" then
            if not (exists user playlist playlistName of theDevice) then
                make new user playlist at theDevice with properties {name:playlistName}
            end if
            set devicePlaylist to user playlist playlistName of theDevice
            set deviceID to persistent ID of deviceTrack
            if (count of (every track of devicePlaylist whose persistent ID is deviceID)) is 0 then
                duplicate deviceTrack to devicePlaylist
            end if
        end if
    end tell
    return outcome
end run
'''


def music_app_devices():
    """Devices (iPods) Music.app currently shows. Only asks Music.app if it is already open."""
    if not music_app_running():
        return []
    try:
        output = osascript(LIST_SOURCES, timeout=15)
    except Exception as e:
        log(f"Could not list Music sources: {e}")
        return []
    devices = []
    for line in output.splitlines():
        if '\t' not in line:
            continue
        name, kind = line.split('\t', 1)
        if not any(word in kind.lower() for word in NON_DEVICE_KINDS):
            devices.append({'name': name, 'kind': kind})
    return devices


def add_with_music_app(path, playlist, copy_to_device=True, audiobook=False, device_playlist='', folder=''):
    """Add a file to a playlist in Music's OnTheSpot folder (or folder, such as OnTheSpot/Albie). On macOS 10.14 and earlier, where Music
    (iTunes) still lists iPods, also copy it straight on (into device_playlist there too). On later
    macOS Finder syncs the folder's playlists to the iPod. Returns a message."""
    if sys.platform == 'darwin' and not music_app_running():
        subprocess.run(['open', '-gja', 'Music'], capture_output=True)  # open it hidden, in the background
        for _ in range(30):
            time.sleep(1)
            if music_app_running():
                break
        time.sleep(3)  # let it finish loading the library
    persistent_id, _, flag = osascript(ADD_TO_MUSIC, path, playlist, '1' if audiobook else '0', folder or MUSIC_FOLDER,
                                       timeout=300).strip().partition('\t')
    where = f'“{folder.split("/")[-1]} ▸ {playlist}”' if folder and folder != MUSIC_FOLDER else f'“{playlist}”'
    message = f'Added to {where} in Music. Finder copies it to the iPod when it syncs'
    if flag == 'unmarked':
        message += ". Music wouldn't let it be marked as an audiobook, so the iPod won't remember your place"
    if copy_to_device:
        devices = music_app_devices()
        if devices:
            device = devices[0]['name']
            try:
                outcome = osascript(COPY_TO_DEVICE, persistent_id, device, device_playlist or '', timeout=600).strip()
                message = f'Already on {device}' if outcome == 'already there' else f'Copied to {device}'
                if device_playlist:
                    message += f', in the "{device_playlist}" playlist'
            except Exception as e:
                message += f' (copy to {device} failed: {e}. Is it set to manually manage music?)'
    return message


# ---------------------------------------------------------------- mounted iPods

def usb_ipods():
    """iPods plugged in over USB, whether or not they show up as a disk (on current macOS an
    iPod only appears in Finder, and as a disk only with "Enable disk use" on)."""
    if sys.platform != 'darwin':
        return []
    try:
        import plistlib
        output = subprocess.run(['ioreg', '-a', '-r', '-c', 'IOUSBHostDevice', '-d', '1'],
                                capture_output=True, timeout=10).stdout
        devices = plistlib.loads(output) if output else []
    except Exception as e:
        log(f'Could not list USB devices: {e}')
        return []
    return [{'name': str(d.get('USB Product Name')), 'serial': str(d.get('USB Serial Number') or '')}
            for d in devices if d.get('idVendor') == 0x05ac and 'iPod' in str(d.get('USB Product Name', ''))]


def mounted_ipods(extra_paths=()):
    found = []
    roots = ['/Volumes'] if sys.platform == 'darwin' else []
    candidates = list(extra_paths)
    for root in roots:
        try:
            candidates += [os.path.join(root, name) for name in os.listdir(root)]
        except OSError:
            pass
    for mount in candidates:
        rockbox = os.path.isdir(os.path.join(mount, '.rockbox'))
        if not (rockbox or os.path.isdir(os.path.join(mount, 'iPod_Control'))):
            continue
        info = {'name': os.path.basename(mount.rstrip('/')) or mount, 'mount': mount, 'rockbox': rockbox}
        try:
            usage = shutil.disk_usage(mount)
            info.update(total=usage.total, free=usage.free)
        except OSError:
            pass
        found.append(info)
    return found


def safe_name(text, fallback):
    text = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '', text or '').strip().strip('.')
    return text[:120] or fallback


def copy_to_rockbox(src, ipod, job):
    ext = os.path.splitext(src)[1] or os.path.splitext(job.get('filename', ''))[1]
    audiobook = job.get('kind') == 'audiobook'
    artist = safe_name(job.get('author') if audiobook else (job.get('album_artist') or job.get('artist')), 'Unknown Artist')
    album = safe_name(job.get('book') if audiobook else job.get('album'), 'Unknown Album')
    title = safe_name(job.get('title'), 'Track')
    number = job.get('track_number') or 0
    name = f"{number:02d} {title}{ext}" if number else f"{title}{ext}"
    folder = os.path.join(ipod['mount'], 'Audiobooks' if audiobook else 'Music', artist, album)
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, name)
    shutil.copyfile(src, dest + '.part')
    os.replace(dest + '.part', dest)
    message = f"Copied to {ipod['name']} (Rockbox)"
    if job.get('device_playlist'):
        add_to_rockbox_playlist(ipod, job['device_playlist'], job.get('playlist_position') or 0, dest)
        message += f', in the "{job["device_playlist"]}" playlist'
    return message


def add_to_rockbox_playlist(ipod, name, position, song_path):
    """Keep /Playlists/<name>.m3u8 in playlist order as its songs arrive one at a time.
    A hidden sidecar file remembers each song's position."""
    folder = os.path.join(ipod['mount'], 'Playlists')
    os.makedirs(folder, exist_ok=True)
    base = safe_name(name, 'Playlist')
    order_file = os.path.join(folder, f'.{base}.order.json')
    try:
        with open(order_file) as f:
            order = json.load(f)
    except (OSError, ValueError):
        order = {}
    entry = '/' + os.path.relpath(song_path, ipod['mount']).replace(os.sep, '/')
    order = {k: v for k, v in order.items() if v != entry}
    order[str(position or (max(map(int, order), default=0) + 1))] = entry
    with open(order_file, 'w') as f:
        json.dump(order, f)
    with open(os.path.join(folder, base + '.m3u8'), 'w', encoding='utf-8') as f:
        f.write('#EXTM3U\n' + ''.join(order[k] + '\n' for k in sorted(order, key=int)))


# ---------------------------------------------------------------- talking to OnTheSpot

class Server:
    def __init__(self, base, username=None, password=None):
        self.base = base.rstrip('/')
        self.username, self.password = username, password
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))

    def login(self):
        data = None
        if self.username:
            data = urllib.parse.urlencode({'username': self.username, 'password': self.password or ''}).encode()
        self.opener.open(f'{self.base}/login', data=data, timeout=30).read()

    def _open(self, path, body=None, timeout=60):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(f'{self.base}{path}', data=data,
                                         headers={'Content-Type': 'application/json'} if data else {})
        wanted = urllib.parse.urlparse(request.full_url).path
        response = self.opener.open(request, timeout=timeout)
        if urllib.parse.urlparse(response.geturl()).path != wanted:
            # Bounced to the login page (new session after a server restart, or not logged in yet).
            response.close()
            self.login()
            response = self.opener.open(request, timeout=timeout)
            if urllib.parse.urlparse(response.geturl()).path != wanted:
                response.close()
                raise RuntimeError('OnTheSpot rejected the login. Check --username / --password.')
        return response

    def json(self, path, body=None):
        return json.loads(self._open(path, body).read() or b'null')

    def download(self, path, dest):
        with self._open(path, timeout=600) as response, open(dest, 'wb') as out:
            shutil.copyfileobj(response, out)
        return dest


def describe_devices(extra_paths):
    music = music_app_devices()
    mounted = mounted_ipods(extra_paths)
    return music, mounted


def process(server, job, music, mounted, keep_dir):
    rockbox = next((m for m in mounted if m['rockbox']), None)
    job_id = urllib.parse.quote(job['job_id'])
    with tempfile.TemporaryDirectory() as tmp:
        if rockbox:
            src = server.download(f"/api/ipod/agent/file/{job_id}?raw=1", os.path.join(tmp, job.get('filename_raw') or 'track'))
            return copy_to_rockbox(src, rockbox, job)
        if sys.platform != 'darwin':
            raise RuntimeError('No Rockbox iPod is mounted, and Music is only available on macOS')
        os.makedirs(keep_dir, exist_ok=True)
        # Music keeps referring to the file if "Copy files to Music Media folder" is off, so keep it.
        dest = os.path.join(keep_dir, f"{job['track_id']}{os.path.splitext(job.get('filename') or '.m4a')[1]}")
        server.download(f"/api/ipod/agent/file/{job_id}", dest + '.part')
        os.replace(dest + '.part', dest)
        return add_with_music_app(dest, job.get('playlist') or 'OnTheSpot', job.get('copy_to_device', True),
                                  audiobook=job.get('kind') == 'audiobook',
                                  device_playlist=job.get('device_playlist') or '',
                                  folder=job.get('music_folder') or '')


def run(args):
    server = Server(args.server, args.username, args.password)
    extra = [p for p in (args.rockbox_path or []) if p]
    keep_dir = os.path.join(SUPPORT_DIR, 'iPod files')
    log(f'OnTheSpot iPod helper started, server {server.base}')
    try:
        server.login()
    except (urllib.error.URLError, OSError) as e:
        log(f'Cannot reach OnTheSpot yet: {e}')
    connected = None
    last_heartbeat = 0
    was_ready = None
    while True:
        try:
            music, mounted = describe_devices(extra)
            running = music_app_running()
            if time.time() - last_heartbeat > 10:
                server.json('/api/ipod/agent/heartbeat', {
                    'hostname': platform.node().split('.')[0], 'version': AGENT_VERSION,
                    'music_app_running': running, 'music_app_devices': music, 'mounted_ipods': mounted,
                    'usb_ipods': usb_ipods(), 'finder_sync': sys.platform == 'darwin',
                })
                last_heartbeat = time.time()
            if connected is not True:
                log('Connected to OnTheSpot')
                connected = True
            # On a Mac songs go into Music, and Finder syncs them whenever the iPod is plugged in,
            # so there's no need to wait for the iPod. Elsewhere only a Rockbox iPod can take them.
            ready = sys.platform == 'darwin' or any(m['rockbox'] for m in mounted) or args.playlist_only
            if ready != was_ready:
                log('Ready to take songs' if ready else 'Waiting for a Rockbox iPod')
                was_ready = ready
            if not ready:
                if args.once:
                    return
                time.sleep(args.interval)
                continue
            job = server.json('/api/ipod/agent/next', {})
            if not job:
                if args.once:
                    return
                time.sleep(args.interval)
                continue
            log(f"Sending “{job.get('title')}” by {job.get('artist') or 'unknown artist'}")
            try:
                message = process(server, job, music, mounted, keep_dir)
                server.json(f"/api/ipod/agent/report/{urllib.parse.quote(job['job_id'])}", {'status': 'done', 'message': message})
                log(f'  {message}')
            except Exception as e:
                server.json(f"/api/ipod/agent/report/{urllib.parse.quote(job['job_id'])}", {'status': 'failed', 'message': str(e)})
                log(f'  Failed: {e}')
        except (urllib.error.URLError, OSError, RuntimeError, ValueError) as e:
            if connected is not False:
                log(f'Cannot reach OnTheSpot at {server.base}: {e}. Retrying…')
                connected = False
            time.sleep(max(args.interval, 10))
        if args.once:
            return


# ---------------------------------------------------------------- LaunchAgent

def install(args):
    os.makedirs(SUPPORT_DIR, exist_ok=True)
    target = os.path.join(SUPPORT_DIR, 'onthespot-ipod-agent.py')
    if os.path.realpath(__file__) != os.path.realpath(target):
        shutil.copyfile(os.path.realpath(__file__), target)
    program = [sys.executable, target, '--server', args.server]
    if args.username:
        program += ['--username', args.username, '--password', args.password or '']
    for path in args.rockbox_path or []:
        program += ['--rockbox-path', path]
    if args.playlist_only:
        program.append('--playlist-only')
    plist_path = os.path.expanduser(f'~/Library/LaunchAgents/{LABEL}.plist')
    os.makedirs(os.path.dirname(plist_path), exist_ok=True)
    items = '\n'.join(f'        <string>{_xml(p)}</string>' for p in program)
    with open(plist_path, 'w') as f:
        f.write(f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>{LABEL}</string>
    <key>ProgramArguments</key>
    <array>
{items}
    </array>
    <key>RunAtLoad</key><true/>
    <key>KeepAlive</key><true/>
    <key>ProcessType</key><string>Background</string>
    <key>StandardOutPath</key><string>{_xml(LOG_PATH)}</string>
    <key>StandardErrorPath</key><string>{_xml(LOG_PATH)}</string>
</dict>
</plist>
''')
    if args.username:
        os.chmod(plist_path, 0o600)
    subprocess.run(['launchctl', 'bootout', f'gui/{os.getuid()}/{LABEL}'], capture_output=True)
    result = subprocess.run(['launchctl', 'bootstrap', f'gui/{os.getuid()}', plist_path], capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f'Could not start the helper: {result.stderr.strip()}')
    print(f'Installed. The iPod helper now runs in the background and starts at login.\n'
          f'  Server: {args.server}\n  Log:    {LOG_PATH}\n'
          'The first time a song is sent, macOS asks whether it may control Music: choose OK.')


def uninstall():
    plist_path = os.path.expanduser(f'~/Library/LaunchAgents/{LABEL}.plist')
    subprocess.run(['launchctl', 'bootout', f'gui/{os.getuid()}/{LABEL}'], capture_output=True)
    if os.path.exists(plist_path):
        os.remove(plist_path)
    print('The iPod helper has been removed.')


def _xml(text):
    return str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def main():
    parser = argparse.ArgumentParser(description='Put songs from OnTheSpot onto the iPod plugged into this Mac.')
    parser.add_argument('--server', help='OnTheSpot web UI address, e.g. http://192.168.1.116:5000')
    parser.add_argument('--username', help='Web UI username, if the login page is enabled')
    parser.add_argument('--password', help='Web UI password, if the login page is enabled')
    parser.add_argument('--rockbox-path', action='append', help='Mount point of a Rockbox iPod outside /Volumes')
    parser.add_argument('--playlist-only', action='store_true',
                        help='Take songs even with no iPod connected: they go into the Music playlist to sync later')
    parser.add_argument('--interval', type=float, default=5, help='Seconds between checks (default 5)')
    parser.add_argument('--install', action='store_true', help='Run in the background and start at login')
    parser.add_argument('--uninstall', action='store_true', help='Stop and remove the background helper')
    parser.add_argument('--once', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.uninstall:
        return uninstall()
    if not args.server:
        parser.error('--server is required')
    if not re.match(r'^https?://', args.server):
        args.server = 'http://' + args.server
    if args.install:
        return install(args)
    try:
        run(args)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
