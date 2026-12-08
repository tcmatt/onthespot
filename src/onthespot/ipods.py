"""The iPods songs can be sent to, one per person, kept in the settings folder as ipods.json.

Each iPod gets its own folder inside Music's OnTheSpot folder (OnTheSpot/Albie), holding its music
playlist, its audiobook playlist and any OnTheSpot playlists sent to it. In Finder, each iPod is
set to sync just its own folder, so everyone gets their own music."""
import json
import os
import threading
import time
import uuid

from .otsconfig import config_dir
from .runtimedata import get_logger

logger = get_logger("ipods")

MAX_NAME = 40
MAX_PLAYLIST = 100

_lock = threading.Lock()
_ipods = None  # id -> {'id', 'name', 'serial', 'music_playlist', 'audiobook_playlist', 'created'}


def _path():
    return os.path.join(config_dir(), 'ipods.json')


def _load():
    global _ipods
    if _ipods is not None:
        return
    try:
        with open(_path()) as f:
            data = json.load(f)
        _ipods = {i['id']: i for i in data if isinstance(i, dict) and i.get('id')}
    except FileNotFoundError:
        _ipods = {}
    except Exception as e:
        logger.error(f"Could not read iPods: {e}")
        _ipods = {}


def _save():
    path = _path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.tmp', 'w') as f:
        json.dump(sorted(_ipods.values(), key=lambda i: i['created']), f, indent=1)
    os.replace(path + '.tmp', path)


def _clean(value, limit):
    return ' '.join(str(value or '').split())[:limit]


def _clean_name(name):
    # The name becomes a folder in Music, and the helper splits folder paths on "/".
    name = _clean(name, MAX_NAME).replace('/', '-')
    if not name:
        raise ValueError('Give the iPod a name, such as whose it is')
    return name


def default_playlists(name):
    return f"{name}'s Music", f"{name}'s Audiobooks"


def get_all():
    with _lock:
        _load()
        return sorted((dict(i) for i in _ipods.values()), key=lambda i: i['created'])


def get(ipod_id):
    if not ipod_id:
        return None
    with _lock:
        _load()
        i = _ipods.get(ipod_id)
        return dict(i) if i else None


def by_serial(serial):
    if not serial:
        return None
    with _lock:
        _load()
        return next((dict(i) for i in _ipods.values() if i.get('serial') == serial), None)


def save(ipod_id=None, name=None, serial=None, music_playlist=None, audiobook_playlist=None):
    """Create an iPod (no ipod_id) or change one. Returns it."""
    with _lock:
        _load()
        if ipod_id:
            if ipod_id not in _ipods:
                raise KeyError('No such iPod')
            ipod = dict(_ipods[ipod_id])  # change a copy, so a refused change leaves it as it was
        else:
            ipod = {'id': uuid.uuid4().hex[:12], 'name': '', 'serial': '', 'created': time.time()}
        if name is not None or not ipod_id:
            ipod['name'] = _clean_name(name)
        clash = next((o for o in _ipods.values() if o['name'].lower() == ipod['name'].lower() and o['id'] != ipod['id']), None)
        if clash:
            raise ValueError(f"There's already {clash['name']}'s iPod")
        music_default, audiobook_default = default_playlists(ipod['name'])
        if music_playlist is not None or not ipod.get('music_playlist'):
            ipod['music_playlist'] = _clean(music_playlist, MAX_PLAYLIST) or music_default
        if audiobook_playlist is not None or not ipod.get('audiobook_playlist'):
            ipod['audiobook_playlist'] = _clean(audiobook_playlist, MAX_PLAYLIST) or audiobook_default
        if serial is not None:
            serial = _clean(serial, 64)
            if serial:
                # An iPod belongs to one person: take it off anyone else.
                for other in _ipods.values():
                    if other.get('serial') == serial and other['id'] != ipod['id']:
                        other['serial'] = ''
            ipod['serial'] = serial
        _ipods[ipod['id']] = ipod
        _save()
        return dict(ipod)


def delete(ipod_id):
    with _lock:
        _load()
        if _ipods.pop(ipod_id, None) is None:
            return False
        _save()
        return True
