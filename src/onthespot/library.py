"""Local library: indexes audio files under the audio download path and the audiobooks folder
for the web UI player and the iPod sender. Files in the audiobooks folder, and .m4b files
anywhere, are audiobooks; their chapters are grouped into books by album tag or folder."""
import hashlib
import os
import threading
import time
from mutagen import File as MutagenFile
from .otsconfig import config
from .runtimedata import get_logger

logger = get_logger("library")

AUDIO_EXTENSIONS = {'.mp3', '.m4a', '.m4b', '.mp4', '.aac', '.flac', '.ogg', '.oga', '.opus', '.wav', '.aiff', '.aif', '.wma'}
COVER_NAMES = ('cover.jpg', 'cover.png', 'folder.jpg', 'folder.png', 'front.jpg', 'front.png')
MIME_TYPES = {
    '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.m4b': 'audio/mp4', '.mp4': 'audio/mp4', '.aac': 'audio/aac',
    '.flac': 'audio/flac', '.ogg': 'audio/ogg', '.oga': 'audio/ogg', '.opus': 'audio/ogg',
    '.wav': 'audio/wav', '.aiff': 'audio/aiff', '.aif': 'audio/aiff', '.wma': 'audio/x-ms-wma',
}

_lock = threading.Lock()
_tracks = {}        # id -> track dict
_mtimes = {}        # id -> file mtime the entry was built from
_last_scan = 0.0
SCAN_INTERVAL = 15  # seconds between automatic rescans


def library_root():
    return os.path.realpath(config.get('audio_download_path'))


def audiobook_root():
    return os.path.realpath(config.get('audiobook_path') or os.environ.get('OTS_AUDIOBOOK_PATH')
                            or os.path.join(library_root(), 'Audiobooks'))


def library_roots():
    """Folders to scan, without scanning a folder twice when one sits inside the other."""
    roots = []
    for root in (library_root(), audiobook_root()):
        if not any(root == r or root.startswith(r + os.sep) for r in roots):
            roots = [r for r in roots if not r.startswith(root + os.sep)] + [root]
    return roots


def _within(path, root):
    return path == root or path.startswith(root + os.sep)


def is_audiobook_path(path):
    return _within(os.path.realpath(path), audiobook_root()) or path.lower().endswith('.m4b')


def track_id(path):
    return hashlib.sha1(os.path.realpath(path).encode('utf-8', 'surrogateescape')).hexdigest()[:16]


def _first(tags, *keys):
    if not tags:
        return ''
    for key in keys:
        try:
            value = tags.get(key)
        except (KeyError, ValueError):
            continue
        if value:
            value = value[0] if isinstance(value, list) else value
            text = getattr(value, 'text', value)
            if isinstance(text, list):
                text = text[0] if text else ''
            if isinstance(text, tuple):
                text = text[0]
            return str(text).strip()
    return ''


def _read_track(path, root):
    rel = os.path.relpath(path, root)
    stem = os.path.splitext(os.path.basename(path))[0]
    audiobook = is_audiobook_path(path)
    track = {
        'kind': 'audiobook' if audiobook else 'music',
        'id': track_id(path),
        'path': path,
        'rel_path': rel,
        'format': os.path.splitext(path)[1].lower().lstrip('.'),
        'size': os.path.getsize(path),
        'added': os.path.getmtime(path),
        'title': stem, 'artist': '', 'album': '', 'album_artist': '',
        'track_number': 0, 'year': '', 'genre': '', 'duration': 0,
        'has_cover': False,
    }
    try:
        audio = MutagenFile(path)
    except Exception as e:
        logger.debug(f"Could not read tags of {path}: {e}")
        audio = None
    if audio is not None:
        if audio.info and getattr(audio.info, 'length', None):
            track['duration'] = round(audio.info.length)
        tags = audio.tags
        track['title'] = _first(tags, 'TIT2', '\xa9nam', 'title', 'TITLE') or stem
        track['artist'] = _first(tags, 'TPE1', '\xa9ART', 'artist', 'ARTIST')
        track['album'] = _first(tags, 'TALB', '\xa9alb', 'album', 'ALBUM')
        track['album_artist'] = _first(tags, 'TPE2', 'aART', 'albumartist', 'ALBUMARTIST') or track['artist']
        track['genre'] = _first(tags, 'TCON', '\xa9gen', 'genre', 'GENRE')
        track['year'] = _first(tags, 'TDRC', 'TYER', '\xa9day', 'date', 'DATE', 'year')[:4]
        number = _first(tags, 'TRCK', 'tracknumber', 'TRACKNUMBER')
        if not number and tags is not None and 'trkn' in tags:
            number = str(tags['trkn'][0][0])
        try:
            track['track_number'] = int(str(number).split('/')[0])
        except ValueError:
            pass
        track['has_cover'] = _embedded_cover(audio) is not None
    if not track['has_cover']:
        track['has_cover'] = _folder_cover(path) is not None
    if audiobook:
        # A book is its album tag, or failing that the folder its chapters are in.
        folder = os.path.basename(os.path.dirname(path))
        in_root_folder = os.path.realpath(os.path.dirname(path)) in (audiobook_root(), library_root())
        track['book'] = track['album'] or (stem if in_root_folder else folder)
        track['author'] = track['album_artist'] or track['artist']
    return track


def _embedded_cover(audio):
    """Return (bytes, mime) for the first embedded picture of a mutagen file, or None."""
    try:
        tags = audio.tags
        pictures = getattr(audio, 'pictures', None)
        if pictures:
            return pictures[0].data, pictures[0].mime or 'image/jpeg'
        if tags is None:
            return None
        if hasattr(tags, 'getall'):  # ID3
            apic = tags.getall('APIC')
            if apic:
                return apic[0].data, apic[0].mime or 'image/jpeg'
        if 'covr' in tags:  # MP4
            cover = tags['covr'][0]
            mime = 'image/png' if getattr(cover, 'imageformat', 0) == 14 else 'image/jpeg'
            return bytes(cover), mime
        if 'metadata_block_picture' in tags:  # Vorbis / Opus
            import base64
            from mutagen.flac import Picture
            picture = Picture(base64.b64decode(tags['metadata_block_picture'][0]))
            return picture.data, picture.mime or 'image/jpeg'
    except Exception:
        return None
    return None


def _folder_cover(path):
    folder = os.path.dirname(path)
    for name in COVER_NAMES:
        candidate = os.path.join(folder, name)
        if os.path.isfile(candidate):
            return candidate
    return None


def scan(force=False):
    """Refresh the index, re-reading only files that are new or changed."""
    global _last_scan
    if not force and time.time() - _last_scan < SCAN_INTERVAL:
        return
    seen = set()
    found = {}
    for root in library_roots():
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith('.')]
            for name in filenames:
                if name.startswith('.') or os.path.splitext(name)[1].lower() not in AUDIO_EXTENSIONS:
                    continue
                path = os.path.join(dirpath, name)
                tid = track_id(path)
                seen.add(tid)
                try:
                    mtime = os.path.getmtime(path)
                except OSError:
                    continue
                with _lock:
                    cached = _tracks.get(tid)
                    if cached and _mtimes.get(tid) == mtime:
                        continue
                found[tid] = (path, mtime, root)
    new_entries = {}
    for tid, (path, mtime, root) in found.items():
        try:
            new_entries[tid] = (_read_track(path, root), mtime)
        except OSError as e:
            logger.debug(f"Skipping {path}: {e}")
    with _lock:
        for tid in list(_tracks):
            if tid not in seen:
                del _tracks[tid]
                _mtimes.pop(tid, None)
        for tid, (track, mtime) in new_entries.items():
            _tracks[tid] = track
            _mtimes[tid] = mtime
        _last_scan = time.time()


def get_tracks(force=False):
    scan(force=force)
    with _lock:
        return [dict(t) for t in _tracks.values()]


def get_track(tid):
    with _lock:
        track = _tracks.get(tid)
    if track is None:
        scan(force=True)
        with _lock:
            track = _tracks.get(tid)
    if track and os.path.isfile(track['path']) and any(_within(os.path.realpath(track['path']), r) for r in library_roots()):
        return dict(track)
    return None


def get_cover(tid):
    """Return (bytes, mime) or (path, None) for a track's artwork, or None."""
    track = get_track(tid)
    if not track:
        return None
    try:
        audio = MutagenFile(track['path'])
        if audio is not None:
            embedded = _embedded_cover(audio)
            if embedded:
                return embedded
    except Exception:
        pass
    folder = _folder_cover(track['path'])
    if folder:
        return folder, None
    return None


def public_track(track):
    """Strip absolute paths before sending a track to the browser."""
    track = dict(track)
    track.pop('path', None)
    return track
