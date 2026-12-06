"""Playlists the user builds from their library, kept in the settings folder as playlists.json."""
import json
import os
import threading
import time
import uuid

from .otsconfig import config_dir
from .runtimedata import get_logger

logger = get_logger("playlists")

MAX_NAME = 100

_lock = threading.Lock()
_playlists = None  # id -> {'id', 'name', 'track_ids', 'created', 'updated'}


def _path():
    return os.path.join(config_dir(), 'playlists.json')


def _load():
    global _playlists
    if _playlists is not None:
        return
    try:
        with open(_path()) as f:
            data = json.load(f)
        _playlists = {p['id']: p for p in data if isinstance(p, dict) and p.get('id')}
    except FileNotFoundError:
        _playlists = {}
    except Exception as e:
        logger.error(f"Could not read playlists: {e}")
        _playlists = {}


def _save():
    path = _path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.tmp', 'w') as f:
        json.dump(sorted(_playlists.values(), key=lambda p: p['created']), f, indent=1)
    os.replace(path + '.tmp', path)


def _clean_name(name):
    name = ' '.join(str(name or '').split())[:MAX_NAME]
    if not name:
        raise ValueError('Give the playlist a name')
    return name


def _clean_ids(ids):
    out = []
    for i in ids or []:
        i = str(i)
        if i and len(i) <= 64:
            out.append(i)
    return out


def get_all():
    with _lock:
        _load()
        return sorted((dict(p, track_ids=list(p['track_ids'])) for p in _playlists.values()),
                      key=lambda p: p['name'].lower())


def get(playlist_id):
    with _lock:
        _load()
        p = _playlists.get(playlist_id)
        return dict(p, track_ids=list(p['track_ids'])) if p else None


def create(name, track_ids=()):
    name = _clean_name(name)
    with _lock:
        _load()
        if any(p['name'].lower() == name.lower() for p in _playlists.values()):
            raise ValueError(f'You already have a playlist called "{name}"')
        now = time.time()
        p = {'id': uuid.uuid4().hex[:12], 'name': name, 'track_ids': [], 'created': now, 'updated': now}
        for tid in _clean_ids(track_ids):
            if tid not in p['track_ids']:
                p['track_ids'].append(tid)
        _playlists[p['id']] = p
        _save()
        return dict(p)


def update(playlist_id, name=None, track_ids=None):
    """Rename a playlist and/or replace its songs (in the given order)."""
    with _lock:
        _load()
        p = _playlists.get(playlist_id)
        if not p:
            raise KeyError('No such playlist')
        if name is not None:
            name = _clean_name(name)
            if any(o['name'].lower() == name.lower() and o['id'] != playlist_id for o in _playlists.values()):
                raise ValueError(f'You already have a playlist called "{name}"')
            p['name'] = name
        if track_ids is not None:
            p['track_ids'] = list(dict.fromkeys(_clean_ids(track_ids)))
        p['updated'] = time.time()
        _save()
        return dict(p)


def add(playlist_id, track_ids):
    """Append songs that aren't already in the playlist. Returns how many were added."""
    with _lock:
        _load()
        p = _playlists.get(playlist_id)
        if not p:
            raise KeyError('No such playlist')
        added = 0
        for tid in _clean_ids(track_ids):
            if tid not in p['track_ids']:
                p['track_ids'].append(tid)
                added += 1
        p['updated'] = time.time()
        _save()
        return added


def delete(playlist_id):
    with _lock:
        _load()
        if _playlists.pop(playlist_id, None) is None:
            return False
        _save()
        return True


def forget_track(track_id):
    """Take a deleted file out of every playlist."""
    with _lock:
        _load()
        changed = False
        for p in _playlists.values():
            if track_id in p['track_ids']:
                p['track_ids'].remove(track_id)
                changed = True
        if changed:
            _save()
