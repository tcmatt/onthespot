import os
# Required for librespot-python
os.environ['PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION'] = 'python'
import argparse
import json
import shutil
import subprocess
import sys
import threading
import tempfile
import time
import traceback
import zipfile
from flask import Flask, jsonify, render_template, redirect, request, send_file, url_for, flash, Response
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from .accounts import FillAccountPool, get_account_token
from .api.apple_music import apple_music_get_track_metadata, apple_music_add_account
from .api.bandcamp import bandcamp_get_track_metadata
from .api.deezer import deezer_get_track_metadata, deezer_add_account
from .api.qobuz import qobuz_get_track_metadata, qobuz_add_account
from .api.soundcloud import soundcloud_get_track_metadata, soundcloud_add_account
from .api.spotify import MirrorSpotifyPlayback, spotify_new_session, spotify_get_track_metadata, spotify_get_podcast_episode_metadata
from .api.tidal import tidal_get_track_metadata
from .api.youtube_music import youtube_music_get_track_metadata, youtube_music_add_account
from .api.crunchyroll import crunchyroll_get_episode_metadata, crunchyroll_add_account
from .api.generic import generic_add_account
from .downloader import DownloadWorker, RetryWorker
from .otsconfig import cache_dir, config_dir, config
from .parse_item import parsingworker, parse_url
from .runtimedata import get_logger, account_pool, pending, download_queue, download_queue_lock, pending_lock, parsing, parsing_lock, \
    METADATA_ATTEMPTS, mark_metadata_failed, requeue_metadata_failure
from .search import get_search_results
from .utils import format_bytes
from . import ipod, ipods, library, playlists

logger = get_logger("web")
os.environ['FLASK_ENV'] = 'production'
web_resources = os.path.join(config.app_root, 'resources', 'web')
app = Flask('OnTheSpot', template_folder=web_resources, static_folder=web_resources)
app.secret_key = os.urandom(24)
login_manager = LoginManager()
login_manager.init_app(app)


class QueueWorker(threading.Thread):
    def __init__(self):
        super().__init__()

    def run(self):
        while True:
            item = local_id = None
            try:
                if pending:
                    local_id = next(iter(pending))
                    with pending_lock:
                        item = pending.pop(local_id)
                    token = get_account_token(item['item_service'])
                    item_metadata = globals()[f"{item['item_service']}_get_{item['item_type']}_metadata"](token, item['item_id'])
                    if item_metadata:
                        with download_queue_lock:
                            download_queue[local_id] = {
                                'local_id': local_id,
                                'available': True,
                                "item_service": item["item_service"],
                                "item_type": item["item_type"],
                                'item_id': item['item_id'],
                                'item_status': 'Waiting',
                                "file_path": None,
                                "item_name": item_metadata["title"],
                                "item_by": item_metadata["artists"],
                                'parent_category': item['parent_category'],
                                'playlist_name': item.get('playlist_name'),
                                'playlist_by': item.get('playlist_by'),
                                'playlist_number': item.get('playlist_number'),
                                'item_thumbnail': item_metadata["image_url"],
                                'item_url': item_metadata["item_url"],
                                'progress': 0
                            }
                    else:
                        raise RuntimeError('the service returned no details')
                else:
                    time.sleep(0.2)
            except Exception as e:
                if item is None:
                    logger.error(f"Queue worker error: {e}\nTraceback: {traceback.format_exc()}")
                    time.sleep(1)
                    continue
                attempts = item.get('attempts', 0) + 1
                logger.error(f"Couldn't get details for {item} (attempt {attempts} of {METADATA_ATTEMPTS}): {e}\n"
                             f"Traceback: {traceback.format_exc()}")
                if attempts < METADATA_ATTEMPTS:
                    item['attempts'] = attempts
                    time.sleep(2 * attempts)  # back off rather than hammering the service
                    with pending_lock:
                        pending[local_id] = item
                else:
                    mark_metadata_failed(local_id, item, e)

class User(UserMixin):
    def __init__(self, id):
        self.id = id

@login_manager.user_loader
def load_user(user_id):
    return User(user_id)


login_manager.login_view = "/login"


@app.route('/login', methods=['GET', 'POST'])
def login():
    if not config.get('use_webui_login') or not config.get('webui_username'):
        user = User('guest')
        login_user(user)
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username == config.get('webui_username') and password == config.get('webui_password'):
            user = User(username)
            login_user(user)
            return redirect(url_for('index'))
        flash('Invalid credentials, please try again.')
    return render_template('login.html')


@app.route('/api/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


@app.route('/icons/<path:filename>')
def serve_icons(filename):
    icon_path = os.path.join(config.app_root, 'resources', 'icons', filename)
    return send_file(icon_path)


VIEWS = ('search', 'library', 'downloads', 'ipod', 'settings', 'about')


def render_app(view):
    config_path = os.path.join(config_dir(), 'otsconfig.json')
    with open(config_path, 'r') as config_file:
        config_data = json.load(config_file)
    for key in ('ipod_playlist_name', 'ipod_audiobook_playlist_name', 'ipod_copy_to_device', 'ipod_auto_send',
                'ipod_lossless_to_alac', 'audiobook_path'):
        config_data.setdefault(key, config.get(key))
    client_keys = [k for k in config_data if k.startswith(('enable_search_', 'download_queue_show_', 'ipod_'))]
    client_keys += ['audiobook_path']
    client_keys += ['show_search_thumbnails', 'show_download_thumbnails', 'download_copy_btn', 'download_open_btn',
                    'download_delete_btn', 'use_webui_login']
    client_config = {k: config_data.get(k, config.get(k)) for k in client_keys}
    return render_template('app.html', view=view, config=config_data, client_config=client_config, account_pool=account_pool,
                           version=config.get("version"),
                           statistics=f"{config.get('total_downloaded_items')} / {format_bytes(config.get('total_downloaded_data'))}")


@app.route('/')
@login_required
def index():
    return redirect(url_for('view_page', view='search'))


@app.route('/download_queue')
@login_required
def download_queue_page():
    return redirect(url_for('view_page', view='downloads'))


@app.route('/<any(search, library, downloads, ipod, settings, about):view>')
@login_required
def view_page(view):
    return render_app(view)


@app.route('/api/search_results')
@login_required
def search_results():
    query = request.args.get('q')

    requested = [t for t in request.args.get('types', '').split(',') if t]
    content_types = []
    if config.get('enable_search_tracks'):
        content_types.append('track')
    if config.get('enable_search_playlists'):
        content_types.append('playlist')
    if config.get('enable_search_albums'):
        content_types.append('album')
    if config.get('enable_search_artists'):
        content_types.append('artist')
    if config.get('enable_search_podcasts'):
        content_types.append('show')
    if config.get('enable_search_episodes'):
        content_types.append('episode')
    if config.get('enable_search_audiobooks'):
        content_types.append('audiobook')

    if requested:
        content_types = [t for t in requested if t in ('track', 'playlist', 'album', 'artist', 'show', 'episode', 'audiobook')]

    results = get_search_results(query, content_types=content_types)
    return jsonify(results)


@app.route('/api/clear_items', methods=['POST'])
@login_required
def clear_items():
    keys_to_delete = []
    for local_id, item in download_queue.items():
        if item["item_status"] in ("Downloaded", "Already Exists", "Cancelled", "Unavailable", "Deleted"):
            keys_to_delete.append(local_id)
    for key in keys_to_delete:
        del download_queue[key]
    return jsonify(success=True)


@app.route('/api/cancel_items', methods=['POST'])
@login_required
def cancel_items():
    with parsing_lock:
        parsing.clear()
    with pending_lock:
        pending.clear()
    for local_id, item in download_queue.items():
        if item["item_status"] == "Waiting":
            with download_queue_lock:
                download_queue[local_id]['item_status'] = 'Cancelled'
    return jsonify(success=True)


@app.route('/api/retry_items', methods=['POST'])
@login_required
def retry_items():
    for local_id, item in list(download_queue.items()):
        if item["item_status"] in ("Failed", "Cancelled") and requeue_metadata_failure(local_id):
            continue
        if item["item_status"] in ("Failed", "Cancelled"):
            with download_queue_lock:
                download_queue[local_id]['item_status'] = 'Waiting'
    return jsonify(success=True)


@app.route('/api/restart', methods=['POST'])
@login_required
def restart():
    logger.info("Caching Download Queue...")
    with open(os.path.join(cache_dir(), 'cached_download_queue.txt'), 'w') as file:
        for local_id, item in download_queue.items():
            file.write(item['item_url'] + '\n')
    logger.info("Restarting...")
    subprocess.Popen([sys.executable, '-m', 'onthespot.web'] + (sys.argv[1:]))
    os._exit(0)


@app.route('/api/download_queue')
@login_required
def get_items():
    with download_queue_lock:
        items = {local_id: dict(item) for local_id, item in download_queue.items()}
    for item in items.values():
        file_path = item.get('file_path')
        if item.get('item_status') in ('Downloaded', 'Already Exists') and file_path \
                and os.path.splitext(file_path)[1].lower() in library.AUDIO_EXTENSIONS:
            item['library_id'] = library.track_id(file_path)
    return Response(json.dumps(items, sort_keys=True), mimetype='application/json')

@app.route('/api/cancel/<path:local_id>', methods=['POST'])
@login_required
def cancel_item(local_id):
    download_queue[local_id]['item_status'] = 'Cancelled'
    return jsonify(success=True)


@app.route('/api/retry/<path:local_id>', methods=['POST'])
@login_required
def retry_item(local_id):
    if requeue_metadata_failure(local_id):
        return jsonify(success=True)
    download_queue[local_id]['item_status'] = 'Waiting'
    return jsonify(success=True)


@app.route('/api/download/<path:local_id>')
@login_required
def download_media(local_id):
    if local_id != 'logs':
        return send_file(download_queue[local_id]['file_path'], as_attachment=True)
    else:
        return send_file(os.path.join(cache_dir(), "logs", config.session_uuid, "onthespot.log"), as_attachment=True)

@app.route('/api/parse_url/<path:url>', methods=['POST'])
@login_required
def parse_download(url):
    parse_url(url)
    return jsonify(success=True)


@app.route('/api/delete/<path:local_id>', methods=['DELETE'])
@login_required
def delete_media(local_id):
    os.remove(download_queue[local_id]['file_path'])
    download_queue[local_id]['item_status'] = 'Deleted'
    return jsonify(success=True)


@app.route('/api/update_settings', methods=['POST'])
@login_required
def update_settings():
    data = request.json
    for key, value in data.items():
        if isinstance(value, str) and value.isdigit():
            value = int(value)
        config.set(key, value)
        config.save()
    return jsonify(success=True)


@app.route('/api/add_account', methods=['POST'])
@login_required
def add_account():
    account = request.get_json()
    if account['service'] == 'apple_music':
        apple_music_add_account(account['password'])
    elif account['service'] == "bandcamp":
        bandcamp_add_account()
    elif account['service'] == "deezer":
        deezer_add_account(account['password'])
    elif account['service'] == "qobuz":
        qobuz_add_account(account['email'], account['password'])
    elif account['service'] == "soundcloud":
        soundcloud_add_account(account['password'])
    elif account['service'] == "youtube_music":
        youtube_music_add_account()
    elif account['service'] == "crunchyroll":
        crunchyroll_add_account(account['email'], account['password'])
    elif account['service'] == "generic":
        generic_add_account()
    config.set('active_account_number', config.get('active_account_number') + 1)
    config.save()
    return jsonify(success=True)


@app.route('/api/remove_account/<path:uuid>', methods=['DELETE'])
@login_required
def remove_account(uuid):
    accounts = config.get('accounts').copy()
    for i, account in enumerate(accounts):
        if account['uuid'] == uuid:
            account_number = i
    del account_pool[account_number]
    del accounts[account_number]
    config.set('accounts', accounts)
    config.set('active_account_number', 0)
    config.save()
    return jsonify(success=True)


@app.route('/api/clear_cache', methods=['DELETE'])
@login_required
def clear_cache():
    shutil.rmtree(os.path.join(cache_dir(), "reqcache"))
    shutil.rmtree(os.path.join(cache_dir(), "logs"))
    return jsonify(success=True)


@app.route('/api/library')
@login_required
def library_tracks():
    sent = ipod.sent_records()
    tracks = []
    for track in library.get_tracks(force=request.args.get('rescan') == '1'):
        track = library.public_track(track)
        track['on_ipod'] = track['id'] in sent
        track['sent_to'] = sent.get(track['id'], {}).get('ipods', [])
        tracks.append(track)
    tracks.sort(key=lambda t: t['added'], reverse=True)
    return jsonify(tracks=tracks, root=library.library_root(), audiobook_root=library.audiobook_root())


@app.route('/api/library/stream/<track_id>')
@login_required
def library_stream(track_id):
    track = library.get_track(track_id)
    if not track:
        return jsonify(error='Track not found'), 404
    mimetype = library.MIME_TYPES.get(os.path.splitext(track['path'])[1].lower(), 'application/octet-stream')
    return send_file(track['path'], mimetype=mimetype, conditional=True)


@app.route('/api/library/cover/<track_id>')
@login_required
def library_cover(track_id):
    cover = library.get_cover(track_id)
    if not cover:
        return send_file(os.path.join(config.app_root, 'resources', 'icons', 'onthespot.png'))
    data, mime = cover
    if mime is None:
        response = send_file(data)
    else:
        response = Response(data, mimetype=mime)
    response.headers['Cache-Control'] = 'private, max-age=3600'
    return response


@app.route('/api/library/upload_audiobook', methods=['POST'])
@login_required
def library_upload_audiobook():
    """Save uploaded audiobook files into <audiobooks folder>/<book title>/."""
    def clean(name):
        name = ''.join(c for c in name if c not in '\\/:*?"<>|' and ord(c) >= 32).strip().strip('.')
        return name[:150]
    book = clean(request.form.get('book', ''))
    files = request.files.getlist('files')
    if not book or not files:
        return jsonify(error='Give the book a title and choose at least one audio file'), 400
    folder = os.path.join(library.audiobook_root(), book)
    os.makedirs(folder, exist_ok=True)
    saved = 0
    for upload in files:
        name = clean(os.path.basename(upload.filename or ''))
        if not name or os.path.splitext(name)[1].lower() not in library.AUDIO_EXTENSIONS | {'.jpg', '.jpeg', '.png'}:
            continue
        upload.save(os.path.join(folder, name))
        saved += 1
    if not saved:
        return jsonify(error='None of those files are audio files OnTheSpot can use'), 400
    library.scan(force=True)
    return jsonify(success=True, saved=saved, book=book)


@app.route('/api/library/cover', methods=['POST'])
@login_required
def library_set_cover():
    """Set cover art for tracks from an uploaded image or an image URL."""
    if request.files.get('file'):
        ids = [i for i in request.form.get('ids', '').split(',') if i]
        image = request.files['file'].read()
    else:
        data = request.get_json(silent=True) or {}
        ids, url = data.get('ids', []), str(data.get('url', '')).strip()
        if not url.startswith(('http://', 'https://')):
            return jsonify(error='That isn\'t an image link'), 400
        try:
            import requests
            response = requests.get(url, timeout=20, stream=True, headers={'User-Agent': 'OnTheSpot'})
            response.raise_for_status()
            image = response.raw.read(10 * 1024 * 1024 + 1, decode_content=True)
        except Exception as e:
            return jsonify(error=f"Couldn't download that image: {e}"), 400
        if len(image) > 10 * 1024 * 1024:
            return jsonify(error='That image is over 10 MB'), 400
    if not ids or not image:
        return jsonify(error='Choose an image and at least one track'), 400
    try:
        count, failed = library.set_cover(ids, image)
    except (ValueError, KeyError) as e:
        return jsonify(error=str(e).strip("'")), 400
    return jsonify(success=True, updated=count - len(failed), failed=failed)


@app.route('/api/library/cover_search')
@login_required
def library_cover_search():
    """Find cover art in Apple's public iTunes catalogue (audiobooks first, then books)."""
    import requests
    query = request.args.get('q', '').strip()
    if not query:
        return jsonify([])
    results, seen = [], set()
    for media in ('audiobook', 'ebook'):
        try:
            data = requests.get('https://itunes.apple.com/search', timeout=15,
                                params={'term': query, 'media': media, 'limit': 12}).json()
        except Exception as e:
            logger.info(f"Cover search failed: {e}")
            continue
        for item in data.get('results', []):
            art = item.get('artworkUrl100') or item.get('artworkUrl60')
            if not art:
                continue
            art = art.replace('100x100bb', '1000x1000bb').replace('60x60bb', '1000x1000bb')
            if art in seen:
                continue
            seen.add(art)
            results.append({'title': item.get('collectionName') or item.get('trackName') or '',
                            'author': item.get('artistName') or '', 'art': art,
                            'thumb': art.replace('1000x1000bb', '300x300bb')})
        if len(results) >= 8:
            break
    return jsonify(results[:16])


@app.route('/api/library/delete/<track_id>', methods=['DELETE'])
@login_required
def library_delete(track_id):
    track = library.get_track(track_id)
    if not track:
        return jsonify(error='Track not found'), 404
    os.remove(track['path'])
    playlists.forget_track(track_id)
    library.scan(force=True)
    return jsonify(success=True)


@app.route('/api/playlists')
@login_required
def playlists_list():
    return jsonify(playlists.get_all())


@app.route('/api/playlists', methods=['POST'])
@login_required
def playlists_create():
    data = request.get_json(silent=True) or {}
    try:
        return jsonify(playlists.create(data.get('name'), data.get('ids', [])))
    except ValueError as e:
        return jsonify(error=str(e)), 400


@app.route('/api/playlists/<playlist_id>', methods=['POST'])
@login_required
def playlists_update(playlist_id):
    """Rename ({"name"}) and/or reorder or remove songs ({"ids": [...] in the new order})."""
    data = request.get_json(silent=True) or {}
    try:
        return jsonify(playlists.update(playlist_id, name=data.get('name'), track_ids=data.get('ids')))
    except KeyError:
        return jsonify(error='Playlist not found'), 404
    except ValueError as e:
        return jsonify(error=str(e)), 400


@app.route('/api/playlists/<playlist_id>/add', methods=['POST'])
@login_required
def playlists_add(playlist_id):
    try:
        added = playlists.add(playlist_id, (request.get_json(silent=True) or {}).get('ids', []))
    except KeyError:
        return jsonify(error='Playlist not found'), 404
    return jsonify(success=True, added=added)


@app.route('/api/playlists/<playlist_id>', methods=['DELETE'])
@login_required
def playlists_delete(playlist_id):
    if not playlists.delete(playlist_id):
        return jsonify(error='Playlist not found'), 404
    return jsonify(success=True)


@app.route('/api/playlists/<playlist_id>/send', methods=['POST'])
@login_required
def playlists_send(playlist_id):
    """Send a playlist's songs to the iPod and build the same playlist there."""
    playlist = playlists.get(playlist_id)
    if not playlist:
        return jsonify(error='Playlist not found'), 404
    ids = [tid for tid in playlist['track_ids'] if library.get_track(tid)]
    if not ids:
        return jsonify(error='This playlist has no songs in your library'), 400
    try:
        jobs = ipod.enqueue(ids, playlist=playlist['name'], ipod_id=(request.get_json(silent=True) or {}).get('ipod'))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    return jsonify(success=True, jobs=jobs)


@app.route('/api/ipod/status')
@login_required
def ipod_status():
    return jsonify(ipod.status())


@app.route('/api/ipod/send', methods=['POST'])
@login_required
def ipod_send():
    data = request.get_json(silent=True) or {}
    try:
        jobs = ipod.enqueue(data.get('ids', []), ipod_id=data.get('ipod'))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    return jsonify(success=True, jobs=jobs)


@app.route('/api/ipods')
@login_required
def ipods_list():
    return jsonify(ipods.get_all())


@app.route('/api/ipods', methods=['POST'])
@app.route('/api/ipods/<ipod_id>', methods=['POST'])
@login_required
def ipods_save(ipod_id=None):
    """Add an iPod, or change one: {"name", "serial", "music_playlist", "audiobook_playlist"}."""
    data = request.get_json(silent=True) or {}
    try:
        return jsonify(ipods.save(ipod_id, name=data.get('name'), serial=data.get('serial'),
                                  music_playlist=data.get('music_playlist'),
                                  audiobook_playlist=data.get('audiobook_playlist')))
    except KeyError:
        return jsonify(error='iPod not found'), 404
    except ValueError as e:
        return jsonify(error=str(e)), 400


@app.route('/api/ipods/<ipod_id>', methods=['DELETE'])
@login_required
def ipods_delete(ipod_id):
    if not ipods.delete(ipod_id):
        return jsonify(error='iPod not found'), 404
    return jsonify(success=True)


@app.route('/api/ipod/jobs')
@login_required
def ipod_jobs():
    return jsonify(ipod.get_jobs())


@app.route('/api/ipod/clear_jobs', methods=['POST'])
@login_required
def ipod_clear_jobs():
    ipod.clear_finished_jobs()
    return jsonify(success=True)


@app.route('/api/ipod/cancel/<job_id>', methods=['POST'])
@login_required
def ipod_cancel(job_id):
    return jsonify(success=ipod.cancel(job_id))


@app.route('/ipod-agent.py')
def ipod_agent_script():
    # The Mac helper; plain source, so it's served without a login to make setup a one-liner.
    return send_file(os.path.join(config.app_root, 'ipod_agent.py'), mimetype='text/x-python',
                     as_attachment=True, download_name='onthespot-ipod-agent.py')


@app.route('/api/ipod/agent/heartbeat', methods=['POST'])
@login_required
def ipod_agent_heartbeat():
    ipod.agent_heartbeat(request.get_json(silent=True) or {})
    return jsonify(success=True)


@app.route('/api/ipod/agent/next', methods=['POST'])
@login_required
def ipod_agent_next():
    return jsonify(ipod.agent_next())


@app.route('/api/ipod/agent/file/<job_id>')
@login_required
def ipod_agent_file(job_id):
    try:
        path, track = ipod.agent_file(job_id, raw=request.args.get('raw') == '1')
    except KeyError as e:
        return jsonify(error=str(e)), 404
    except Exception as e:
        return jsonify(error=str(e)), 500
    return send_file(path, as_attachment=True, download_name=ipod.export_name(track, path))


@app.route('/api/ipod/agent/report/<job_id>', methods=['POST'])
@login_required
def ipod_agent_report(job_id):
    data = request.get_json(silent=True) or {}
    try:
        found = ipod.agent_report(job_id, data.get('status'), data.get('message', ''))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    return jsonify(success=found)


@app.route('/api/ipod/eject', methods=['POST'])
@login_required
def ipod_eject():
    mount = (request.get_json(silent=True) or {}).get('mount', '')
    try:
        ipod.eject(mount)
    except Exception as e:
        return jsonify(success=False, error=str(e)), 400
    return jsonify(success=True)


@app.route('/api/ipod/export')
@login_required
def ipod_export():
    ids = [i for i in request.args.get('ids', '').split(',') if i]
    tracks = [t for t in (library.get_track(i) for i in ids) if t]
    if not tracks:
        return jsonify(error='No tracks selected'), 400
    try:
        files = [(ipod.prepare_file(t), t) for t in tracks]
    except Exception as e:
        return jsonify(error=str(e)), 500
    if len(files) == 1:
        path, track = files[0]
        return send_file(path, as_attachment=True, download_name=ipod.export_name(track, path))
    archive = tempfile.NamedTemporaryFile(suffix='.zip', delete=False)
    used = set()
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_STORED) as zf:
        for path, track in files:
            name = ipod.export_name(track, path)
            stem, ext = os.path.splitext(name)
            n = 2
            while name in used:
                name = f"{stem} ({n}){ext}"
                n += 1
            used.add(name)
            zf.write(path, name)
    archive.close()
    response = send_file(archive.name, as_attachment=True, download_name='OnTheSpot for iPod.zip')
    response.call_on_close(lambda: os.remove(archive.name))
    return response


def main():
    config.migration()
    print(f'OnTheSpot Version: {config.get("version")}')
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', type=str, default='127.0.0.1', help='Host IP address')
    parser.add_argument('--port', type=int, default=5000, help='Port number')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    args = parser.parse_args()

    fill_account_pool = FillAccountPool()

    fill_account_pool.finished.connect(lambda: logger.info("Finished filling account pool."))
    fill_account_pool.progress.connect(lambda message, status: logger.info(f"{message} {'Success' if status else 'Failed'}"))

    fill_account_pool.start()

    thread = threading.Thread(target=parsingworker)
    thread.daemon = True
    thread.start()

    for _ in range(config.get('maximum_queue_workers')):
        queue_worker = QueueWorker()
        queue_worker.start()

    for _ in range(config.get('maximum_download_workers')):
        download_worker = DownloadWorker()
        download_worker.start()

    if config.get('enable_retry_worker'):
        retryworker = RetryWorker()
        retryworker.start()

    fill_account_pool.wait()

    ipod.ensure_started()

    if config.get('mirror_spotify_playback'):
        mirrorplayback = MirrorSpotifyPlayback()
        mirrorplayback.start()

    cached_file_path = os.path.join(cache_dir(), 'cached_download_queue.txt')
    if os.path.isfile(cached_file_path):
        logger.info(f'Found cached download queue at {cached_file_path}, appending items to download queue...')
        get_search_results(cached_file_path)
        os.remove(cached_file_path)

    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == '__main__':
    main()
