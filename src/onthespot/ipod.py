"""Getting downloaded tracks onto an iPod.

Two ways, picked automatically:

* local: OnTheSpot runs on the Mac the iPod is plugged into. Tracks are added to a Music.app
  playlist and copied straight onto an iPod set to "Manually manage music".
* agent: OnTheSpot runs elsewhere (a Pi, an Unraid server, ...). "Send to iPod" queues tracks,
  and the helper in ipod_agent.py, running on the Mac the iPod is plugged into, fetches and
  delivers them. Set OTS_IPOD_MODE=agent to use this on a Mac server too.

Formats the iPod cannot play are converted with ffmpeg on the server first."""
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from collections import deque
from . import ipod_agent, ipods
from .library import get_track, track_id
from .otsconfig import config, cache_dir, config_dir
from .runtimedata import get_logger, download_queue, download_queue_lock

logger = get_logger("ipod")

# Formats Music.app imports and an iPod Classic/Nano plays as-is.
NATIVE_FORMATS = {'mp3', 'm4a', 'mp4', 'aac', 'wav', 'aiff', 'aif'}
LOSSLESS_FORMATS = {'flac', 'wav', 'aiff', 'aif'}
FINISHED = ('done', 'failed')
AGENT_TIMEOUT = 30        # seconds without a heartbeat before the Mac helper counts as gone
CLAIM_TIMEOUT = 15 * 60   # seconds before a transfer the helper never reported on is retried
MAX_JOBS = 300

_jobs = {}                # job_id -> job, insertion ordered
_jobs_lock = threading.RLock()
_local_queue = deque()
_local_event = threading.Event()
_sent_lock = threading.Lock()
_agent = {'last_seen': 0}
_started = False


def is_macos():
    return sys.platform == 'darwin'


def mode():
    if os.environ.get('OTS_IPOD_MODE') in ('agent', 'local'):
        return os.environ['OTS_IPOD_MODE']
    return 'local' if is_macos() else 'agent'


# ---------------------------------------------------------------- device detection (local mode)

def detect_ipods():
    """iPods mounted on this machine (Disk Mode / "Enable disk use")."""
    found = []
    for info in ipod_agent.mounted_ipods():
        mount = info['mount']
        info['model'] = ''
        try:
            with open(os.path.join(mount, 'iPod_Control', 'Device', 'SysInfo'), 'r', errors='ignore') as f:
                for line in f:
                    if line.startswith('ModelNumStr:'):
                        info['model'] = line.split(':', 1)[1].strip()
        except OSError:
            pass
        found.append(info)
    return found


def agent_connected():
    return time.time() - _agent['last_seen'] < AGENT_TIMEOUT


def status():
    base = {
        'mode': mode(),
        'platform': sys.platform,
        'ffmpeg_available': bool(config.get('_ffmpeg_bin_path')),
        'settings': {
            'ipod_playlist_name': config.get('ipod_playlist_name'),
            'ipod_copy_to_device': config.get('ipod_copy_to_device'),
            'ipod_auto_send': config.get('ipod_auto_send'),
            'ipod_lossless_to_alac': config.get('ipod_lossless_to_alac'),
        },
        'ipods': ipods.get_all(),
    }
    if mode() == 'local':
        running = ipod_agent.music_app_running()
        base.update(music_app_available=True, music_app_running=running,
                    music_app_devices=ipod_agent.music_app_devices() if running else [],
                    mounted_ipods=detect_ipods(), usb_ipods=ipod_agent.usb_ipods(), finder_sync=True, agent=None)
    else:
        connected = agent_connected()
        base.update(music_app_available=False,
                    music_app_running=connected and _agent.get('music_app_running', False),
                    music_app_devices=_agent.get('music_app_devices', []) if connected else [],
                    mounted_ipods=_agent.get('mounted_ipods', []) if connected else [],
                    usb_ipods=_agent.get('usb_ipods', []) if connected else [],
                    finder_sync=connected and _agent.get('finder_sync', False),
                    agent={'connected': connected, 'hostname': _agent.get('hostname'),
                           'last_seen': _agent['last_seen'] or None})
    for usb in base['usb_ipods']:
        owner = ipods.by_serial(usb.get('serial'))
        usb['owner'] = {'id': owner['id'], 'name': owner['name']} if owner else None
    return base


def eject(mount):
    if mode() != 'local' or mount not in [d['mount'] for d in detect_ipods()]:
        raise ValueError('Not an iPod mounted on this computer')
    result = subprocess.run(['diskutil', 'eject', mount] if is_macos() else ['umount', mount],
                            capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or 'Eject failed')


# ---------------------------------------------------------------- conversion

def _converted_dir():
    path = os.path.join(cache_dir(), 'ipod_converted')
    os.makedirs(path, exist_ok=True)
    return path


def needs_conversion(track):
    return track['format'] not in NATIVE_FORMATS


def prepare_file(track):
    """Return a path to an iPod-playable version of the track, converting with ffmpeg if needed."""
    fmt = track['format']
    if fmt in NATIVE_FORMATS:
        return track['path']
    ffmpeg = config.get('_ffmpeg_bin_path')
    if not ffmpeg:
        raise RuntimeError(f'{fmt.upper()} files need ffmpeg to be converted for the iPod')
    use_alac = fmt in LOSSLESS_FORMATS and config.get('ipod_lossless_to_alac')
    output = os.path.join(_converted_dir(), f"{track['id']}{'-alac' if use_alac else ''}.m4a")
    if os.path.isfile(output) and os.path.getmtime(output) >= os.path.getmtime(track['path']):
        return output
    if fmt == 'm4b':
        codec = ['-c:a', 'copy']  # already AAC: repackage as .m4a so Music treats it as a track
    elif use_alac:
        codec = ['-c:a', 'alac']
    else:
        codec = ['-c:a', 'aac', '-b:a', '96k' if track.get('kind') == 'audiobook' else '256k']
    # Ogg containers keep their tags on the audio stream rather than the file.
    metadata = ['-map_metadata', '0:s:a:0' if fmt in ('ogg', 'oga', 'opus') else '0',
                # An M4B is tagged as an audiobook, and Music on current macOS won't take one of
                # those (it leaves audiobooks to Books). Tag it as normal audio; the Mac helper
                # makes the iPod treat it as an audiobook (remember position, skip in shuffle).
                '-metadata', 'media_type=1']
    temp_output = f"{output}.{uuid.uuid4().hex[:6]}.part.m4a"
    command = [ffmpeg, '-y', '-loglevel', 'error', '-i', track['path'],
               '-map', '0:a:0', '-map', '0:v?', '-c:v', 'copy', '-disposition:v', 'attached_pic',
               *metadata, *codec, '-movflags', '+faststart', temp_output]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        # Some cover art streams can't go into MP4; retry with audio only.
        command = [ffmpeg, '-y', '-loglevel', 'error', '-i', track['path'], '-map', '0:a:0',
                   *metadata, *codec, '-movflags', '+faststart', temp_output]
        result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        if os.path.exists(temp_output):
            os.remove(temp_output)
        raise RuntimeError(f"ffmpeg could not convert the file: {result.stderr.strip()[-300:]}")
    os.replace(temp_output, output)
    return output


def export_name(track, path):
    ext = os.path.splitext(path)[1]
    base = ' - '.join(p for p in (track.get('artist'), track.get('title')) if p) or track['id']
    safe = ''.join(c for c in base if c not in '\\/:*?"<>|').strip()
    return f"{safe}{ext}"


# ---------------------------------------------------------------- sent records

def _sent_path():
    return os.path.join(config_dir(), 'ipod_sent.json')


def sent_records():
    with _sent_lock:
        try:
            with open(_sent_path(), 'r') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}


def _mark_sent(tid, ipod_id=None):
    with _sent_lock:
        try:
            with open(_sent_path(), 'r') as f:
                records = json.load(f)
        except (OSError, ValueError):
            records = {}
        sent_to = set(records.get(tid, {}).get('ipods', []))
        if ipod_id:
            sent_to.add(ipod_id)
        records[tid] = {'at': time.time(), 'ipods': sorted(sent_to)}
        with open(_sent_path(), 'w') as f:
            json.dump(records, f)


# ---------------------------------------------------------------- jobs

def _jobs_path():
    return os.path.join(config_dir(), 'ipod_jobs.json')


def _save_jobs():
    with _jobs_lock:
        finished = [j for j in _jobs if _jobs[j]['status'] in FINISHED]
        while len(_jobs) > MAX_JOBS and finished:
            del _jobs[finished.pop(0)]
        data = list(_jobs.values())
    try:
        with open(_jobs_path() + '.tmp', 'w') as f:
            json.dump(data, f)
        os.replace(_jobs_path() + '.tmp', _jobs_path())
    except OSError as e:
        logger.error(f"Could not save iPod jobs: {e}")


def _load_jobs():
    try:
        with open(_jobs_path(), 'r') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    with _jobs_lock:
        for job in data:
            if job['status'] not in FINISHED and job['status'] not in ('waiting', 'transferring'):
                job['status'] = 'queued'  # local work interrupted by a restart
            _jobs[job['job_id']] = job
            if job['status'] == 'queued' and mode() == 'local':
                _local_queue.append(job['job_id'])
    _local_event.set()


def _update(job_id, **changes):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job:
            job.update(changes, time=time.time())
    _save_jobs()
    return job


def get_jobs():
    with _jobs_lock:
        return [dict(j) for j in reversed(_jobs.values())]


def clear_finished_jobs():
    with _jobs_lock:
        for job_id in [j for j, job in _jobs.items() if job['status'] in FINISHED]:
            del _jobs[job_id]
    _save_jobs()


def cancel(job_id):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job or job['status'] not in ('queued', 'waiting'):
            return False
        job.update(status='failed', message='Cancelled', time=time.time())
    _save_jobs()
    return True


def enqueue(track_ids, playlist=None, ipod_id=None):
    """Queue songs for the iPod. With a playlist name, they also go into that playlist on the
    iPod, in the order given; songs already on the iPod are added to the playlist, not copied again.
    ipod_id picks whose iPod (see ipods.py); without one they go to the shared OnTheSpot folder."""
    ensure_started()
    owner = ipods.get(ipod_id) if ipod_id else None
    if ipod_id and not owner:
        raise ValueError('That iPod has been removed. Reload the page.')
    queued = []
    agent_mode = mode() == 'agent'
    for position, tid in enumerate(track_ids, 1):
        track = get_track(tid)
        if not track:
            continue
        with _jobs_lock:
            if any(j['track_id'] == tid and j.get('playlist') == playlist and j.get('ipod') == ipod_id
                   and j['status'] not in FINISHED
                   for j in _jobs.values()):
                continue  # already on its way
            job = {'job_id': uuid.uuid4().hex[:12], 'track_id': tid, 'title': track['title'],
                   'artist': track['artist'], 'status': 'waiting' if agent_mode else 'queued',
                   'message': 'Waiting for your Mac' if agent_mode else '', 'time': time.time()}
            if playlist:
                job.update(playlist=playlist, position=position)
            if owner:
                job.update(ipod=owner['id'], ipod_name=owner['name'])
            _jobs[job['job_id']] = job
        if not agent_mode:
            _local_queue.append(job['job_id'])
        queued.append(job['job_id'])
    _save_jobs()
    _local_event.set()
    return queued


# ---------------------------------------------------------------- local mode worker

def playlist_for(track, job=None):
    if job and job.get('playlist'):
        return job['playlist']
    owner = ipods.get(job.get('ipod')) if job else None
    if owner:
        return owner['audiobook_playlist'] if track.get('kind') == 'audiobook' else owner['music_playlist']
    if track.get('kind') == 'audiobook':
        return config.get('ipod_audiobook_playlist_name') or 'Audiobooks'
    return config.get('ipod_playlist_name') or 'OnTheSpot'


def music_folder_for(job):
    """The folder in Music the song goes in: OnTheSpot, or OnTheSpot/<name> for someone's iPod."""
    owner = ipods.get(job.get('ipod')) if job else None
    # Keep the name the job was queued with if the iPod has since been removed.
    name = owner['name'] if owner else job.get('ipod_name') if job else None
    return f"{ipod_agent.MUSIC_FOLDER}/{name}" if name else ipod_agent.MUSIC_FOLDER


def _deliver_locally(job_id, track, job):
    _update(job_id, status='converting' if needs_conversion(track) else 'adding')
    path = prepare_file(track)
    _update(job_id, status='adding')
    return ipod_agent.add_with_music_app(path, playlist_for(track, job), config.get('ipod_copy_to_device'),
                                         audiobook=track.get('kind') == 'audiobook',
                                         device_playlist=job.get('playlist') or '',
                                         folder=music_folder_for(job))


def _worker():
    while True:
        _local_event.wait()
        while _local_queue:
            job_id = _local_queue.popleft()
            with _jobs_lock:
                job = _jobs.get(job_id)
                if not job or job['status'] != 'queued':
                    continue
                tid = job['track_id']
                job = dict(job)
            track = get_track(tid)
            try:
                if not track:
                    raise RuntimeError('The file is no longer in the library')
                _update(job_id, status='done', message=_deliver_locally(job_id, track, job))
                _mark_sent(tid, job.get('ipod'))
            except Exception as e:
                logger.error(f"Sending {tid} to iPod failed: {e}")
                _update(job_id, status='failed', message=str(e))
        _local_event.clear()


# ---------------------------------------------------------------- agent mode (Mac helper)

def agent_heartbeat(data):
    _agent.update(last_seen=time.time(), hostname=str(data.get('hostname', ''))[:80],
                  version=data.get('version'), music_app_running=bool(data.get('music_app_running')),
                  music_app_devices=list(data.get('music_app_devices') or [])[:5],
                  mounted_ipods=list(data.get('mounted_ipods') or [])[:5],
                  usb_ipods=list(data.get('usb_ipods') or [])[:5], finder_sync=bool(data.get('finder_sync')))


def agent_next():
    """Hand the next waiting job to the Mac helper, with what it needs to file the song."""
    _agent['last_seen'] = time.time()
    now = time.time()
    with _jobs_lock:
        for job in _jobs.values():
            stale = job['status'] == 'transferring' and now - job.get('claimed_at', 0) > CLAIM_TIMEOUT
            if job['status'] == 'waiting' or stale:
                track = get_track(job['track_id'])
                if not track:
                    job.update(status='failed', message='The file is no longer in the library', time=now)
                    continue
                job.update(status='transferring', message=f"Sending to {_agent.get('hostname') or 'your Mac'}",
                           claimed_at=now, time=now)
                ext = '.m4a' if needs_conversion(track) else os.path.splitext(track['path'])[1]
                payload = {
                    'job_id': job['job_id'], 'track_id': track['id'], 'title': track['title'],
                    'artist': track['artist'], 'album': track['album'], 'album_artist': track['album_artist'],
                    'track_number': track['track_number'], 'filename': export_name(track, 'x' + ext),
                    'filename_raw': os.path.basename(track['path']),
                    'kind': track.get('kind', 'music'), 'book': track.get('book'), 'author': track.get('author'),
                    'playlist': playlist_for(track, job),
                    'music_folder': music_folder_for(job),
                    'device_playlist': job.get('playlist') or '',
                    'playlist_position': job.get('position') or 0,
                    'copy_to_device': bool(config.get('ipod_copy_to_device')),
                }
                break
        else:
            payload = None
    if payload:
        _save_jobs()
    return payload


def agent_file(job_id, raw=False):
    with _jobs_lock:
        job = _jobs.get(job_id)
        tid = job and job['track_id']
    if not job:
        raise KeyError('Unknown job')
    track = get_track(tid)
    if not track:
        raise KeyError('The file is no longer in the library')
    if raw:
        return track['path'], track
    if needs_conversion(track):
        _update(job_id, message='Converting for the iPod')
    path = prepare_file(track)
    _update(job_id, message=f"Sending to {_agent.get('hostname') or 'your Mac'}")
    return path, track


def agent_report(job_id, status_, message):
    if status_ not in FINISHED:
        raise ValueError('status must be done or failed')
    job = _update(job_id, status=status_, message=str(message)[:500])
    if job and status_ == 'done':
        _mark_sent(job['track_id'], job.get('ipod'))
    return bool(job)


# ---------------------------------------------------------------- auto send

def _auto_send_watcher():
    """Send tracks that finish downloading to the iPod when ipod_auto_send is on."""
    handled = set()
    first_pass = True
    while True:
        try:
            with download_queue_lock:
                finished = [(lid, item.get('file_path')) for lid, item in download_queue.items()
                            if item.get('item_status') == 'Downloaded' and item.get('file_path')]
            new = [(lid, path) for lid, path in finished if lid not in handled]
            handled.update(lid for lid, _ in new)
            if not first_pass and new and config.get('ipod_auto_send'):
                ids = [track_id(path) for _, path in new if os.path.isfile(path)]
                if ids:
                    enqueue(ids)
            first_pass = False
        except Exception as e:
            logger.error(f"iPod auto-send watcher error: {e}")
        time.sleep(3)


def ensure_started():
    global _started
    if _started:
        return
    _started = True
    _load_jobs()
    threading.Thread(target=_worker, daemon=True, name='ipod-sender').start()
    threading.Thread(target=_auto_send_watcher, daemon=True, name='ipod-auto-send').start()
