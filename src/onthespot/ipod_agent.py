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
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

AGENT_VERSION = 2
NON_DEVICE_KINDS = ('library', 'radio', 'cd', 'store', 'apple music', 'shared')
LABEL = 'com.onthespot.ipod-agent'
SUPPORT_DIR = os.path.expanduser('~/Library/Application Support/OnTheSpot')
LOG_PATH = os.path.expanduser('~/Library/Logs/onthespot-ipod-agent.log')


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
    tell application "Music"
        if not (exists user playlist playlistName) then
            make new user playlist with properties {name:playlistName}
        end if
        set newTrack to add theFile to user playlist playlistName
        if isAudiobook then
            -- Music can't mark tracks as audiobooks any more; this gets the iPod to resume
            -- where you left off and keeps chapters out of shuffle.
            set bookmarkable of newTrack to true
            set shufflable of newTrack to false
            set genre of newTrack to "Audiobook"
        end if
        return persistent ID of newTrack
    end tell
end run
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


def add_with_music_app(path, playlist, copy_to_device=True, audiobook=False, device_playlist=''):
    """Add a file to a Music playlist and copy it onto the first iPod Music shows (into
    device_playlist there too, if given). Returns a message."""
    persistent_id = osascript(ADD_TO_MUSIC, path, playlist, '1' if audiobook else '0')
    message = f'Added to the "{playlist}" playlist in Music'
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
                                  device_playlist=job.get('device_playlist') or '')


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
    last_music_launch = 0
    was_ready = None
    while True:
        try:
            music, mounted = describe_devices(extra)
            running = music_app_running()
            if time.time() - last_heartbeat > 10:
                server.json('/api/ipod/agent/heartbeat', {
                    'hostname': platform.node().split('.')[0], 'version': AGENT_VERSION,
                    'music_app_running': running, 'music_app_devices': music, 'mounted_ipods': mounted,
                })
                last_heartbeat = time.time()
            if connected is not True:
                log('Connected to OnTheSpot')
                connected = True
            # Only take songs when they can actually reach an iPod (unless told otherwise).
            ready = bool(music) or any(m['rockbox'] for m in mounted) or args.playlist_only
            if ready != was_ready:
                log('iPod ready' if ready else 'Waiting for an iPod')
                was_ready = ready
            if not ready:
                apple_ipod = any(not m['rockbox'] for m in mounted)
                if apple_ipod and not running and sys.platform == 'darwin' and time.time() - last_music_launch > 120:
                    # The iPod only shows up as a device while Music is open: start it in the background.
                    log('iPod plugged in, opening Music in the background')
                    subprocess.run(['open', '-gja', 'Music'], capture_output=True)
                    last_music_launch = time.time()
                time.sleep(args.interval)
                continue
            job = server.json('/api/ipod/agent/next', {})
            if not job:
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
