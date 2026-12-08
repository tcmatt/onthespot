'use strict';
/* OnTheSpot web UI: one page, client-side views, persistent player. */

// ---------------------------------------------------------------- icons
const ICON_PATHS = {
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    library: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    download: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
    ipod: '<rect x="6" y="2" width="12" height="20" rx="2.5"/><rect x="8.5" y="4.5" width="7" height="5" rx="1"/><circle cx="12" cy="15.5" r="3"/>',
    settings: '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    play: '<path d="M7 4.5v15l13-7.5z" fill="currentColor" stroke="none"/>',
    pause: '<rect x="6" y="4.5" width="4" height="15" rx="1" fill="currentColor" stroke="none"/><rect x="14" y="4.5" width="4" height="15" rx="1" fill="currentColor" stroke="none"/>',
    prev: '<path d="M18 5v14L8 12z" fill="currentColor"/><path d="M6 5v14"/>',
    next: '<path d="M6 5v14l10-7z" fill="currentColor"/><path d="M18 5v14"/>',
    shuffle: '<path d="M16 3h5v5"/><path d="M4 20 21 3"/><path d="M21 16v5h-5"/><path d="m15 15 6 6"/><path d="m4 4 5 5"/>',
    repeat: '<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/>',
    repeat1: '<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/><path d="M11 10h1v4"/>',
    volume: '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M19 5a10 10 0 0 1 0 14"/>',
    mute: '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="m22 9-6 6M16 9l6 6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    playlist: '<path d="M3 6h12M3 12h12M3 18h7"/><path d="M18 13v8M14 17h8"/>',
    minus: '<path d="M5 12h14"/>',
    check: '<path d="m5 12 5 5L20 7"/>',
    link: '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
    trash: '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="m19 6-1 14H6L5 6"/>',
    stop: '<path d="M18 6 6 18M6 6l12 12"/>',
    retry: '<path d="M3 12a9 9 0 0 1 15.5-6.2L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15.5 6.2L3 16"/><path d="M3 21v-5h5"/>',
    file: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/><path d="M12 12v6M9 15l3 3 3-3"/>',
    eject: '<path d="M12 4 4 14h16z"/><path d="M4 19h16"/>',
    external: '<path d="M14 4h6v6"/><path d="M20 4 10 14"/><path d="M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5"/>',
    heart: '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
    power: '<path d="M12 3v9"/><path d="M6.3 6.3a8 8 0 1 0 11.4 0"/>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
};

function svg(name) {
    return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[name] || ''}</svg>`;
}

function hydrateIcons(root = document) {
    root.querySelectorAll('.i[data-icon]').forEach(node => {
        if (node.dataset.drawn !== node.dataset.icon) {
            node.innerHTML = svg(node.dataset.icon);
            node.dataset.drawn = node.dataset.icon;
        }
    });
}

function setIcon(node, name) {
    const target = node.classList.contains('i') ? node : node.querySelector('.i');
    target.dataset.icon = name;
    hydrateIcons(target.parentNode || target);
}

// ---------------------------------------------------------------- DOM helpers
function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
        if (value === null || value === undefined || value === false) continue;
        if (key === 'class') node.className = value;
        else if (key === 'dataset') Object.assign(node.dataset, value);
        else if (key.startsWith('on') && typeof value === 'function') node.addEventListener(key.slice(2), value);
        else if (key === 'icon') { node.classList.add('i'); node.dataset.icon = value; node.innerHTML = svg(value); node.dataset.drawn = value; }
        else node.setAttribute(key, value === true ? '' : value);
    }
    for (const child of children.flat()) {
        if (child === null || child === undefined || child === false) continue;
        node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
}

const ic = name => el('span', { icon: name });

function iconButton(name, title, onclick, extra = {}) {
    return el('button', { type: 'button', class: 'icon-btn ' + (extra.class || ''), title, 'aria-label': title, onclick, disabled: extra.disabled }, ic(name));
}

function img(src, cls = 'art') {
    const node = el('img', { class: cls, loading: 'lazy', alt: '', src: src || '/icons/onthespot.png' });
    node.addEventListener('error', () => { node.src = '/icons/onthespot.png'; }, { once: true });
    return node;
}

const $ = id => document.getElementById(id);

// ---------------------------------------------------------------- API + utilities
async function request(method, url, body) {
    const options = { method, headers: {} };
    if (body !== undefined) {
        options.headers['Content-Type'] = 'application/json';
        options.body = JSON.stringify(body);
    }
    const response = await fetch(url, options);
    if (response.redirected && response.url.includes('/login')) {
        window.location.href = '/login';
        throw new Error('Logged out');
    }
    let data = null;
    try { data = await response.json(); } catch (e) { /* empty body */ }
    if (!response.ok) throw new Error((data && data.error) || `${response.status} ${response.statusText}`);
    return data;
}
const api = {
    get: url => request('GET', url),
    post: (url, body) => request('POST', url, body),
    del: url => request('DELETE', url),
};

function toast(message, kind = '') {
    const node = el('div', { class: `toast ${kind}` }, message);
    $('toasts').append(node);
    setTimeout(() => node.remove(), kind === 'bad' ? 7000 : 3500);
}
window.toast = toast;

// Kept global: the settings partial calls it from inline handlers.
window.updateSettings = function (data, quiet = true) {
    Object.assign(OTS.config, data);
    return api.post('/api/update_settings', data)
        .then(() => { if (!quiet) toast('Settings saved', 'ok'); })
        .catch(e => toast(`Couldn't save settings: ${e.message}`, 'bad'));
};

function fmtTime(seconds) {
    if (!isFinite(seconds) || seconds < 0) return '0:00';
    seconds = Math.floor(seconds);
    const h = Math.floor(seconds / 3600), m = Math.floor(seconds % 3600 / 60), s = seconds % 60;
    return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`;
}

function fmtBytes(bytes) {
    if (!bytes) return '0 B';
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
    return `${(bytes / 1024 ** i).toFixed(i > 1 ? 1 : 0)} ${units[i]}`;
}

function serviceName(service) {
    return (service || '').split('_').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
}

function serviceTag(service) {
    if (!service) return null;
    return el('span', { class: 'service' }, img(`/icons/${service}.png`, ''), serviceName(service));
}

function plural(n, word) { return `${n} ${word}${n === 1 ? '' : 's'}`; }

function copyText(text) {
    navigator.clipboard.writeText(text).then(() => toast('Link copied'), () => toast('Could not copy link', 'bad'));
}

// ---------------------------------------------------------------- router
const VIEW_TITLES = { search: 'Search', library: 'Library', downloads: 'Downloads', ipod: 'iPod', settings: 'Settings', about: 'About' };
let currentView = null;
const onShow = {};

function navigate(view, push = true) {
    if (!VIEW_TITLES[view]) view = 'search';
    if (view === currentView) return;
    currentView = view;
    document.querySelectorAll('.view').forEach(section => { section.hidden = section.dataset.view !== view; });
    document.querySelectorAll('[data-nav]').forEach(link => link.classList.toggle('active', link.dataset.nav === view && !link.classList.contains('brand')));
    document.title = `${VIEW_TITLES[view]} · OnTheSpot`;
    if (push) history.pushState({ view }, '', `/${view}`);
    document.querySelector('.main').scrollTop = 0;
    if (onShow[view]) onShow[view]();
}

window.addEventListener('popstate', event => navigate((event.state && event.state.view) || location.pathname.slice(1), false));

// ---------------------------------------------------------------- download queue (shared state)
const TERMINAL = ['Downloaded', 'Already Exists', 'Failed', 'Cancelled', 'Unavailable', 'Deleted'];
let queue = {};
const queueListeners = [];

function statusKind(status) {
    if (status === 'Downloaded' || status === 'Already Exists') return 'ok';
    if (status === 'Failed' || status === 'Unavailable') return 'bad';
    if (status === 'Cancelled' || status === 'Deleted') return '';
    if (status === 'Waiting') return 'warn';
    return 'active';
}

async function pollQueue() {
    try {
        queue = await api.get('/api/download_queue') || {};
    } catch (e) {
        return;
    }
    const items = Object.values(queue);
    const busy = items.filter(i => !TERMINAL.includes(i.item_status)).length;
    const badge = $('nav-downloads-badge');
    badge.hidden = busy === 0;
    badge.textContent = busy;
    queueListeners.forEach(fn => fn(items));
}

function queueByItem() {
    const map = new Map();
    for (const item of Object.values(queue)) map.set(`${item.item_service}:${item.item_id}`, item);
    return map;
}

async function queueUrl(url) {
    await api.post(`/api/parse_url/${encodeURIComponent(url)}`);
    setTimeout(pollQueue, 800);
}

// ---------------------------------------------------------------- library (shared state)
let library = [];
let libraryById = new Map();
let libraryLoaded = false;
let libraryInfo = {};
const libraryListeners = [];

async function loadLibrary(rescan = false) {
    try {
        const data = await api.get(`/api/library${rescan ? '?rescan=1' : ''}`);
        library = data.tracks;
        libraryInfo = { root: data.root, audiobookRoot: data.audiobook_root };
        libraryById = new Map(library.map(t => [t.id, t]));
        libraryLoaded = true;
        libraryListeners.forEach(fn => fn());
    } catch (e) {
        toast(`Couldn't load the library: ${e.message}`, 'bad');
    }
}

async function findTrack(id) {
    if (!libraryById.has(id)) await loadLibrary(true);
    return libraryById.get(id);
}

// The file's timestamp busts the browser cache when its cover changes.
const coverUrl = id => `/api/library/cover/${encodeURIComponent(id)}?v=${Math.round(libraryById.get(id)?.added || 0)}`;

// ---------------------------------------------------------------- cover art picker
const Covers = (() => {
    const dialog = $('cover-dialog');
    let ids = [];

    async function apply(body, isForm) {
        dialog.classList.add('busy');
        try {
            const response = await fetch('/api/library/cover', isForm
                ? { method: 'POST', body }
                : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
            const data = await response.json().catch(() => ({}));
            if (!response.ok) throw new Error(data.error || response.statusText);
            dialog.close();
            toast(data.failed && data.failed.length
                ? `Cover saved, but ${plural(data.failed.length, 'file')} couldn't hold it: ${data.failed.slice(0, 3).join(', ')}`
                : 'Cover saved. Send it to the iPod again to update the art there.', data.failed && data.failed.length ? 'bad' : 'ok');
            await loadLibrary(true);
        } catch (e) {
            toast(`Couldn't set the cover: ${e.message}`, 'bad');
        } finally {
            dialog.classList.remove('busy');
        }
    }

    async function search(query) {
        const box = $('cover-results');
        if (!query.trim()) return;
        box.replaceChildren(el('div', { class: 'loading' }, el('div', { class: 'spinner' }), 'Searching…'));
        try {
            const results = await api.get(`/api/library/cover_search?q=${encodeURIComponent(query)}`);
            if (!results.length) {
                box.replaceChildren(el('div', { class: 'loading' }, 'No covers found. Try fewer words, or upload an image.'));
                return;
            }
            box.replaceChildren(...results.map(r => el('button', {
                type: 'button', class: 'cover-option', title: `${r.title} — ${r.author}`,
                onclick: () => apply({ ids, url: r.art }),
            }, img(r.thumb, ''), el('span', {}, r.title), el('span', {}, r.author))));
        } catch (e) {
            box.replaceChildren(el('div', { class: 'loading' }, `Search failed: ${e.message}`));
        }
    }

    function open(trackIds, title, query) {
        ids = trackIds;
        $('cover-dialog-sub').textContent = `${title} · ${plural(ids.length, 'file')}`;
        $('cover-search').value = query;
        $('cover-url').value = '';
        $('cover-results').replaceChildren();
        dialog.showModal();
        search(query);
    }

    $('cover-search-form').addEventListener('submit', e => { e.preventDefault(); search($('cover-search').value); });
    $('cover-url-form').addEventListener('submit', e => {
        e.preventDefault();
        const url = $('cover-url').value.trim();
        if (url) apply({ ids, url });
    });
    $('cover-upload').addEventListener('click', () => $('cover-upload-input').click());
    $('cover-upload-input').addEventListener('change', e => {
        const file = e.target.files[0];
        e.target.value = '';
        if (!file) return;
        const form = new FormData();
        form.append('ids', ids.join(','));
        form.append('file', file);
        apply(form, true);
    });
    return { open };
})();

// ---------------------------------------------------------------- iPod sending (shared)
let ipodStatus = null;
let ipodJobs = [];
const seenJobs = new Set();
let jobsPrimed = false;
let ipodOwners = [];       // the iPods set up on the iPod page, one per person
const ipodOwnerListeners = [];
function setIpodOwners(list) {
    ipodOwners = list || [];
    ipodOwnerListeners.forEach(fn => fn());
}
async function loadIpodOwners() {
    try { setIpodOwners(await api.get('/api/ipods')); } catch (e) { /* keep what we have */ }
}
const ownerName = id => (ipodOwners.find(o => o.id === id) || {}).name;
const pluggedInOwners = () => new Set(((ipodStatus && ipodStatus.usb_ipods) || []).map(u => u.owner && u.owner.id).filter(Boolean));

// Asks whose iPod songs are for. Resolves to an iPod id, null when no iPods are set up
// (songs go to the shared playlists), or undefined if the dialog was closed.
const IpodChooser = (() => {
    const dialog = $('ipod-choose-dialog');
    let resolve = null;
    function finish(value) {
        const r = resolve;
        resolve = null;
        if (dialog.open) dialog.close();
        if (r) r(value);
    }
    dialog.addEventListener('close', () => finish(undefined));
    async function choose(what) {
        if (!ipodStatus) await loadIpodOwners();  // page just opened: make sure we know the iPods
        if (!ipodOwners.length) return null;
        if (ipodOwners.length === 1) return ipodOwners[0].id;
        const plugged = pluggedInOwners();
        const owners = [...ipodOwners].sort((a, b) => plugged.has(b.id) - plugged.has(a.id));
        $('ipod-choose-sub').textContent = what;
        $('ipod-choices').replaceChildren(...owners.map(o => el('button', { type: 'button', class: 'playlist-choice', onclick: () => finish(o.id) },
            el('div', { class: 'choice-icon' }, ic('ipod')),
            el('div', { class: 't-main' }, el('div', { class: 't-title' }, `${o.name}'s iPod`),
                el('div', { class: 't-sub' }, [o.music_playlist, plugged.has(o.id) ? 'plugged in' : null].filter(Boolean).join(' · '))))));
        return new Promise(r => { resolve = r; dialog.showModal(); });
    }
    return { choose };
})();

async function sendToIpod(ids) {
    ids = [...new Set(ids)].filter(Boolean);
    if (!ids.length) return;
    const ipod = await IpodChooser.choose(plural(ids.length, 'song'));
    if (ipod === undefined) return;
    try {
        reportSent((await api.post('/api/ipod/send', { ids, ipod })).jobs.length, null, ipod);
    } catch (e) {
        toast(`Couldn't send to iPod: ${e.message}`, 'bad');
    }
}

function reportSent(n, playlistName, ipod) {
    const whose = ipod && ownerName(ipod) ? `${ownerName(ipod)}'s iPod` : 'the iPod';
    if (!n) { toast(`Already on its way to ${whose}`); return; }
    const what = playlistName ? `“${playlistName}” (${plural(n, 'song')})` : n === 1 ? 'Song' : `${n} songs`;
    const waiting = ipodStatus && ipodStatus.mode === 'agent' && !(ipodStatus.agent && ipodStatus.agent.connected);
    toast(waiting ? `${what} queued for ${whose}. It'll transfer once the helper on your Mac is running.`
                  : `${what} on the way to ${whose}…`, 'ok');
    pollIpodJobs();
}

// ---------------------------------------------------------------- playlists (shared)
let playlists = [];
const playlistListeners = [];
async function loadPlaylists() {
    try { playlists = await api.get('/api/playlists'); } catch (e) { return; }
    playlistListeners.forEach(fn => fn());
}
const playlistTracks = p => p.track_ids.map(id => libraryById.get(id)).filter(Boolean);

// Up to four different album covers from a playlist, as a 2×2 grid.
function mosaic(tracks) {
    const covers = [];
    for (const t of tracks) {
        if (t.has_cover && !covers.some(c => c.album === t.album)) covers.push(t);
        if (covers.length === 4) break;
    }
    if (covers.length < 4) return el('div', { class: 'mosaic single' }, img(covers[0] ? coverUrl(covers[0].id) : null, ''));
    return el('div', { class: 'mosaic' }, covers.map(t => img(coverUrl(t.id), '')));
}

async function sendPlaylistToIpod(p) {
    const ipod = await IpodChooser.choose(`“${p.name}”`);
    if (ipod === undefined) return;
    try {
        reportSent((await api.post(`/api/playlists/${encodeURIComponent(p.id)}/send`, { ipod })).jobs.length, p.name, ipod);
    } catch (e) {
        toast(`Couldn't send to iPod: ${e.message}`, 'bad');
    }
}

const PlaylistPicker = (() => {
    const dialog = $('playlist-dialog');
    let ids = [];
    let onCreated = null;

    async function addTo(p) {
        try {
            const result = await api.post(`/api/playlists/${encodeURIComponent(p.id)}/add`, { ids });
            dialog.close();
            toast(result.added ? `Added ${plural(result.added, 'song')} to “${p.name}”` : `Already in “${p.name}”`, 'ok');
            loadPlaylists();
        } catch (e) { toast(`Couldn't add to the playlist: ${e.message}`, 'bad'); }
    }

    // open(ids) asks which playlist to add songs to; open([], callback) just makes a new one.
    function open(trackIds, created = null) {
        ids = [...new Set(trackIds)].filter(Boolean);
        onCreated = created;
        const choosing = ids.length > 0;
        $('playlist-dialog-title').textContent = choosing ? 'Add to playlist' : 'New playlist';
        $('playlist-dialog-sub').textContent = choosing ? plural(ids.length, 'song') : '';
        $('playlist-choices').hidden = !choosing;
        $('playlist-new-name').value = '';
        $('playlist-choices').replaceChildren(...(choosing ? playlists : []).map(p => {
            const tracks = playlistTracks(p);
            return el('button', { type: 'button', class: 'playlist-choice', onclick: () => addTo(p) }, mosaic(tracks),
                el('div', { class: 't-main' }, el('div', { class: 't-title' }, p.name), el('div', { class: 't-sub' }, plural(tracks.length, 'song'))));
        }));
        dialog.showModal();
        if (!choosing || !playlists.length) $('playlist-new-name').focus();
    }

    $('playlist-new-form').addEventListener('submit', async e => {
        e.preventDefault();
        const name = $('playlist-new-name').value.trim();
        if (!name) return;
        try {
            const p = await api.post('/api/playlists', { name, ids });
            dialog.close();
            toast(ids.length ? `Created “${p.name}” with ${plural(ids.length, 'song')}` : `Created “${p.name}”`, 'ok');
            await loadPlaylists();
            if (onCreated) onCreated(p);
        } catch (err) { toast(err.message, 'bad'); }
    });
    return { open };
})();

function exportForIpod(ids) {
    toast('Preparing iPod-ready files… your download will start shortly');
    window.location.href = `/api/ipod/export?ids=${ids.map(encodeURIComponent).join(',')}`;
}

// ---------------------------------------------------------------- SEARCH
const Search = (() => {
    const results = $('search-results');
    const trackRows = new Map();   // key -> {item, actions}
    const tileButtons = new Map(); // url -> fab
    let lastQuery = '';

    function syncChips() {
        document.querySelectorAll('#search-types .chip').forEach(chip => chip.classList.toggle('on', !!OTS.config[chip.dataset.key]));
    }

    document.querySelectorAll('#search-types .chip').forEach(chip => chip.addEventListener('click', () => {
        const value = !OTS.config[chip.dataset.key];
        updateSettings({ [chip.dataset.key]: value });
        syncChips();
        if (lastQuery) run(lastQuery);
    }));

    function cleanName(item) {
        let name = (item.item_name || '').trim();
        const meta = [];
        const albumMatch = name.match(/^\[Y:(\d*)\]\s*\[T:(\d*)\]\s*/);
        if (albumMatch) {
            name = name.slice(albumMatch[0].length);
            if (albumMatch[1]) meta.push(albumMatch[1]);
            if (albumMatch[2]) meta.push(plural(Number(albumMatch[2]), 'track'));
        }
        const genres = name.split(/\s+\|\s+GENERES:\s*/);
        if (genres.length > 1) { name = genres[0]; meta.push(genres[1].split('/').slice(0, 2).join(', ')); }
        return { name, meta };
    }

    function trackActions(item) {
        const entry = queueByItem().get(`${item.item_service}:${item.item_id}`);
        const nodes = [];
        if (entry && entry.library_id) {
            nodes.push(iconButton('play', 'Play', async () => {
                const track = await findTrack(entry.library_id);
                if (track) Player.playTracks([track], 0); else toast('Still being indexed, try again in a moment');
            }));
            const onIpod = libraryById.get(entry.library_id)?.on_ipod;
            nodes.push(iconButton(onIpod ? 'check' : 'ipod', onIpod ? 'Already sent to iPod (send again)' : 'Send to iPod',
                () => sendToIpod([entry.library_id]), { class: onIpod ? 'done' : '' }));
        } else if (entry && !TERMINAL.includes(entry.item_status)) {
            const label = entry.item_status === 'Waiting' ? 'Queued' : `${entry.item_status} ${entry.progress || 0}%`;
            nodes.push(el('span', { class: `pill ${statusKind(entry.item_status)}` }, label));
        } else if (entry && statusKind(entry.item_status) === 'bad') {
            nodes.push(el('span', { class: 'pill bad' }, entry.item_status));
            nodes.push(iconButton('retry', 'Try again', () => api.post(`/api/retry/${encodeURIComponent(entry.local_id)}`).then(pollQueue)));
        } else {
            nodes.push(el('button', { type: 'button', class: 'btn small', onclick: async event => {
                event.currentTarget.disabled = true;
                try { await queueUrl(item.item_url); toast(`Downloading “${cleanName(item).name}”`); }
                catch (e) { toast(`Couldn't queue download: ${e.message}`, 'bad'); }
            } }, ic('download'), 'Download'));
        }
        nodes.push(iconButton('link', 'Copy link', () => copyText(item.item_url)));
        return nodes;
    }

    function stateSig(item) {
        const entry = queueByItem().get(`${item.item_service}:${item.item_id}`);
        if (!entry) return 'none';
        return [entry.item_status, entry.progress, entry.library_id, entry.library_id && libraryById.get(entry.library_id)?.on_ipod].join('|');
    }

    function refreshTrackStates() {
        for (const ref of trackRows.values()) {
            const sig = stateSig(ref.item);
            if (sig !== ref.sig) { ref.actions.replaceChildren(...trackActions(ref.item)); ref.sig = sig; }
        }
    }

    function trackRow(item) {
        const { name } = cleanName(item);
        const actions = el('div', { class: 'actions' });
        trackRows.set(`${item.item_service}:${item.item_id}`, { item, actions, sig: stateSig(item) });
        actions.append(...trackActions(item));
        return el('div', { class: 'row-item' },
            OTS.config.show_search_thumbnails ? img(item.item_thumbnail_url) : el('div', { class: 'art' }),
            el('div', { class: 't-main' },
                el('div', { class: 't-title', title: name }, name),
                el('div', { class: 't-sub' }, item.item_by || '', el('span', { class: 'sep' }, '·'), serviceTag(item.item_service))),
            actions);
    }

    function tile(item) {
        const { name, meta } = cleanName(item);
        const fab = el('button', { type: 'button', class: 'fab', title: `Download ${item.item_type}`, 'aria-label': `Download ${name}` }, ic('download'));
        fab.addEventListener('click', async () => {
            try {
                await queueUrl(item.item_url);
                fab.classList.add('done');
                setIcon(fab, 'check');
                toast(`Downloading ${item.item_type} “${name}”`);
            } catch (e) { toast(`Couldn't queue download: ${e.message}`, 'bad'); }
        });
        tileButtons.set(item.item_url, fab);
        const sub = item.item_type === 'artist' ? meta.join(' · ') || 'Artist' : [item.item_by, ...meta].filter(Boolean).join(' · ');
        return el('div', { class: `tile ${item.item_type === 'artist' ? 'round' : ''}` },
            el('div', { class: 'cover' }, OTS.config.show_search_thumbnails ? img(item.item_thumbnail_url, '') : null, fab),
            el('div', { class: 't-title', title: name }, name),
            el('div', { class: 't-sub' }, sub),
            el('div', { class: 't-sub' }, el('a', { href: item.item_url, target: '_blank', rel: 'noopener', class: 'service-link' }, serviceTag(item.item_service))));
    }

    const GROUPS = [
        ['track', 'Songs'], ['album', 'Albums'], ['artist', 'Artists'], ['playlist', 'Playlists'],
        ['show', 'Podcasts'], ['episode', 'Episodes'], ['audiobook', 'Audiobooks'],
    ];

    function render(data, query) {
        trackRows.clear();
        tileButtons.clear();
        if (data === null) {
            results.replaceChildren(el('div', { class: 'empty' }, el('span', { class: 'i big', icon: 'settings' }),
                el('h3', {}, 'Add an account first'),
                el('p', {}, 'Search uses your active account. ', el('a', { href: '/settings', onclick: e => { e.preventDefault(); navigate('settings'); } }, 'Open Settings'))));
            return;
        }
        if (!Array.isArray(data) || data.length === 0) {
            results.replaceChildren(el('div', { class: 'empty' }, el('span', { class: 'i big', icon: 'search' }),
                el('h3', {}, `No results for “${query}”`), el('p', {}, 'Try different words, or switch on more result types above.')));
            return;
        }
        const nodes = [];
        for (const [type, label] of GROUPS) {
            const items = data.filter(item => item.item_type === type);
            if (!items.length) continue;
            nodes.push(el('div', { class: 'section-title' }, el('h2', {}, label), el('small', {}, plural(items.length, 'result'))));
            if (type === 'track' || type === 'episode') nodes.push(el('div', { class: 'list' }, items.map(trackRow)));
            else nodes.push(el('div', { class: 'grid' }, items.map(tile)));
        }
        results.replaceChildren(...nodes);
    }

    async function run(query) {
        query = query.trim();
        if (!query) return;
        navigate('search');
        if (/^https?:\/\//i.test(query)) {
            try {
                await queueUrl(query);
                toast('Link added to Downloads', 'ok');
                $('global-search').value = '';
            } catch (e) { toast(`Couldn't add that link: ${e.message}`, 'bad'); }
            return;
        }
        lastQuery = query;
        $('search-sub').textContent = `Results for “${query}”`;
        results.replaceChildren(el('div', { class: 'loading' }, el('div', { class: 'spinner' }), 'Searching…'));
        const types = [...document.querySelectorAll('#search-types .chip.on')].map(c => c.dataset.type).join(',');
        try {
            const data = await api.get(`/api/search_results?q=${encodeURIComponent(query)}&types=${types}`);
            if (query === lastQuery) render(data, query);
        } catch (e) {
            results.replaceChildren(el('div', { class: 'empty' }, el('h3', {}, 'Search failed'), el('p', {}, e.message)));
        }
    }

    queueListeners.push(() => { if (currentView === 'search') refreshTrackStates(); });
    libraryListeners.push(() => { if (currentView === 'search') refreshTrackStates(); });
    syncChips();
    onShow.search = () => { refreshTrackStates(); if (!lastQuery) $('global-search').focus(); };
    return { run };
})();

// ---------------------------------------------------------------- LIBRARY
const Library = (() => {
    const content = $('library-content');
    const selected = new Set();
    let mode = 'songs';
    let albumKey = null;
    let bookKey = null;
    let playlistId = null;
    let dragFrom = null;
    let limit = 300;
    let visible = [];

    const albumOf = t => `${t.album_artist || t.artist}\u0000${t.album}`;
    const bookOf = t => `${t.author || ''}\u0000${t.book || t.album || ''}`;
    const isBook = t => t.kind === 'audiobook';

    const currentPlaylist = () => playlists.find(p => p.id === playlistId);
    const canReorder = () => !$('library-filter').value.trim() && !$('library-not-on-ipod').checked;

    function filtered() {
        const q = $('library-filter').value.trim().toLowerCase();
        const notOnIpod = $('library-not-on-ipod').checked;
        const wantBooks = mode === 'books';
        const matches = t => !q || `${t.title} ${t.artist} ${t.album} ${t.album_artist} ${t.genre} ${t.book || ''}`.toLowerCase().includes(q);
        if (mode === 'playlists') {
            // A playlist keeps its own order, and may hold songs and chapters alike.
            const p = currentPlaylist();
            return p ? playlistTracks(p).filter(t => !(notOnIpod && t.on_ipod) && matches(t)) : [];
        }
        let tracks = library.filter(t => {
            if (isBook(t) !== wantBooks) return false;
            if (albumKey !== null && albumOf(t) !== albumKey) return false;
            if (bookKey !== null && bookOf(t) !== bookKey) return false;
            if (notOnIpod && t.on_ipod) return false;
            if (!q) return true;
            return `${t.title} ${t.artist} ${t.album} ${t.album_artist} ${t.genre} ${t.book || ''}`.toLowerCase().includes(q);
        });
        const sort = $('library-sort').value;
        const cmp = (a, b) => (a || '').localeCompare(b || '', undefined, { sensitivity: 'base', numeric: true });
        if (albumKey !== null || bookKey !== null) tracks.sort((a, b) => a.track_number - b.track_number || cmp(a.rel_path, b.rel_path));
        else if (sort === 'title') tracks.sort((a, b) => cmp(a.title, b.title));
        else if (sort === 'artist') tracks.sort((a, b) => cmp(a.artist, b.artist) || cmp(a.album, b.album) || a.track_number - b.track_number);
        else if (sort === 'album') tracks.sort((a, b) => cmp(a.album, b.album) || a.track_number - b.track_number);
        return tracks;
    }

    function updateSelectionBar() {
        for (const id of [...selected]) if (!libraryById.has(id)) selected.delete(id);
        $('library-selection').hidden = selected.size === 0;
        $('library-selection-count').textContent = `${plural(selected.size, mode === 'books' ? 'chapter' : 'song')} selected`;
    }

    function songRow(track, index) {
        const checkbox = el('input', { type: 'checkbox', 'aria-label': `Select ${track.title}`, checked: selected.has(track.id) });
        const row = el('tr', { dataset: { id: track.id }, class: selected.has(track.id) ? 'selected' : '' });
        checkbox.addEventListener('change', () => {
            checkbox.checked ? selected.add(track.id) : selected.delete(track.id);
            row.classList.toggle('selected', checkbox.checked);
            updateSelectionBar();
        });
        row.addEventListener('dblclick', () => Player.playTracks(visible, index));
        if (playlistId && canReorder()) makeDraggable(row, track);
        const sub = [track.artist, track.year].filter(Boolean).join(' · ');
        row.append(
            el('td', { class: 'c-check' }, checkbox),
            el('td', { class: 'c-title' }, el('div', { class: 'title-cell' },
                el('div', { class: 'art-wrap' }, img(track.has_cover ? coverUrl(track.id) : null),
                    el('button', { type: 'button', class: 'play-over', title: 'Play', 'aria-label': `Play ${track.title}`, onclick: () => Player.playTracks(visible, index) }, ic('play'))),
                el('div', { class: 't-main' }, el('div', { class: 't-title', title: track.title }, track.title), el('div', { class: 't-sub' }, sub || 'Unknown artist')))),
            el('td', { class: 'c-album', title: track.album }, track.album),
            el('td', { class: 'c-fmt' }, el('span', { class: 'pill' }, track.format.toUpperCase())),
            el('td', { class: 'c-dur' }, track.duration ? fmtTime(track.duration) : ''),
            el('td', { class: 'c-act' }, el('div', { class: 'actions' },
                track.on_ipod
                    ? iconButton('check', 'Sent to iPod (send again)', () => sendToIpod([track.id]), { class: 'done' })
                    : iconButton('ipod', 'Send to iPod', () => sendToIpod([track.id])),
                iconButton('playlist', 'Add to playlist', () => PlaylistPicker.open([track.id])),
                iconButton('file', 'Download for iPod', () => exportForIpod([track.id])),
                playlistId
                    ? iconButton('minus', 'Remove from this playlist', () => removeFromPlaylist(track.id))
                    : iconButton('trash', 'Delete file', () => remove(track)))));
        return row;
    }

    async function savePlaylistOrder(p, ids, undo) {
        p.track_ids = ids;  // show it straight away
        render();
        try {
            await api.post(`/api/playlists/${encodeURIComponent(p.id)}`, { ids });
        } catch (e) {
            toast(`Couldn't save the playlist: ${e.message}`, 'bad');
            p.track_ids = undo;
            render();
        }
    }

    function removeFromPlaylist(tid) {
        const p = currentPlaylist();
        if (p) savePlaylistOrder(p, p.track_ids.filter(id => id !== tid), p.track_ids);
    }

    // Drag a song up or down a playlist to reorder it.
    function makeDraggable(row, track) {
        row.draggable = true;
        const clearMarks = () => content.querySelectorAll('.drop-before, .drop-after').forEach(r => r.classList.remove('drop-before', 'drop-after'));
        const dropsAfter = e => { const box = row.getBoundingClientRect(); return e.clientY > box.top + box.height / 2; };
        row.addEventListener('dragstart', e => {
            dragFrom = track.id;
            row.classList.add('dragging');
            e.dataTransfer.effectAllowed = 'move';
            e.dataTransfer.setData('text/plain', track.id);
        });
        row.addEventListener('dragend', () => { dragFrom = null; row.classList.remove('dragging'); clearMarks(); });
        row.addEventListener('dragover', e => {
            if (!dragFrom || dragFrom === track.id) return;
            e.preventDefault();
            clearMarks();
            row.classList.add(dropsAfter(e) ? 'drop-after' : 'drop-before');
        });
        row.addEventListener('drop', e => {
            e.preventDefault();
            const p = currentPlaylist();
            const moving = dragFrom;
            if (!p || !moving || moving === track.id) return;
            const ids = p.track_ids.filter(id => id !== moving);
            ids.splice(ids.indexOf(track.id) + (dropsAfter(e) ? 1 : 0), 0, moving);
            savePlaylistOrder(p, ids, p.track_ids);
        });
    }

    async function remove(track) {
        if (!confirm(`Delete “${track.title}” from disk? This can't be undone.`)) return;
        try {
            await api.del(`/api/library/delete/${encodeURIComponent(track.id)}`);
            selected.delete(track.id);
            toast('Deleted');
            loadLibrary();
        } catch (e) { toast(`Couldn't delete: ${e.message}`, 'bad'); }
    }

    function renderSongs(tracks) {
        visible = tracks;
        if (!tracks.length && playlistId) {
            const empty = currentPlaylist() && !currentPlaylist().track_ids.length;
            content.replaceChildren(el('div', { class: 'empty' }, el('span', { class: 'i big', icon: 'playlist' }),
                el('h3', {}, empty ? 'This playlist is empty' : 'No songs match'),
                el('p', {}, empty ? 'Go to Songs or Albums, tick some songs and click “Add to playlist”.' : 'Try a different filter.')));
            return;
        }
        if (!tracks.length) {
            content.replaceChildren(el('div', { class: 'empty' }, el('span', { class: 'i big', icon: 'library' }),
                el('h3', {}, library.length ? 'No songs match' : 'Your library is empty'),
                el('p', {}, library.length ? 'Try a different filter.' : 'Download something from Search and it will show up here.')));
            return;
        }
        const allBox = el('input', { type: 'checkbox', 'aria-label': 'Select all', checked: tracks.every(t => selected.has(t.id)) });
        allBox.addEventListener('change', () => {
            tracks.forEach(t => allBox.checked ? selected.add(t.id) : selected.delete(t.id));
            render();
        });
        const shown = tracks.slice(0, limit);
        const table = el('table', { class: playlistId && canReorder() ? 'songs reorderable' : 'songs' },
            el('thead', {}, el('tr', {},
                el('th', { class: 'c-check' }, allBox), el('th', { class: 'c-title' }, 'Title'), el('th', { class: 'c-album' }, 'Album'),
                el('th', { class: 'c-fmt' }, 'Type'), el('th', { class: 'c-dur' }, 'Time'), el('th', { class: 'c-act' }, ''))),
            el('tbody', {}, shown.map(songRow)));
        const nodes = [table];
        if (tracks.length > limit) {
            nodes.push(el('div', { class: 'loading' }, el('button', { type: 'button', class: 'btn', onclick: () => { limit += 500; render(); } },
                `Show more (${tracks.length - limit} hidden)`)));
        }
        content.replaceChildren(...nodes);
        Player.markPlaying();
    }

    function renderAlbums(tracks) {
        const albums = new Map();
        for (const t of tracks) {
            const key = albumOf(t);
            if (!albums.has(key)) albums.set(key, []);
            albums.get(key).push(t);
        }
        if (!albums.size) { renderSongs([]); return; }
        const tiles = [...albums.entries()].map(([key, list]) => {
            list.sort((a, b) => a.track_number - b.track_number);
            const first = list.find(t => t.has_cover) || list[0];
            const fab = el('button', { type: 'button', class: 'fab', title: 'Play album', 'aria-label': `Play ${first.album}` }, ic('play'));
            fab.addEventListener('click', event => { event.stopPropagation(); Player.playTracks(list, 0); });
            return el('div', { class: 'tile clickable', onclick: () => openAlbum(key) },
                el('div', { class: 'cover' }, img(first.has_cover ? coverUrl(first.id) : null, ''), fab),
                el('div', { class: 't-title' }, first.album || 'Unknown album'),
                el('div', { class: 't-sub' }, `${first.album_artist || first.artist || 'Unknown artist'} · ${plural(list.length, 'song')}`));
        });
        content.replaceChildren(el('div', { class: 'grid' }, tiles));
    }

    function renderBooks(tracks) {
        const books = new Map();
        for (const t of tracks) {
            const key = bookOf(t);
            if (!books.has(key)) books.set(key, []);
            books.get(key).push(t);
        }
        if (!books.size) {
            content.replaceChildren(el('div', { class: 'empty' }, el('span', { class: 'i big', icon: 'library' }),
                el('h3', {}, library.some(isBook) ? 'No audiobooks match' : 'No audiobooks yet'),
                el('p', {}, 'Click “Add audiobook” to upload files, or copy them into ',
                    el('code', {}, libraryInfo.audiobookRoot || 'the Audiobooks folder'), '. ',
                    'Use one folder per book; .m4b files work as they are.')));
            return;
        }
        const tiles = [...books.entries()].map(([key, list]) => {
            const first = list.find(t => t.has_cover) || list[0];
            const total = list.reduce((sum, t) => sum + (t.duration || 0), 0);
            const sent = list.every(t => t.on_ipod);
            const fab = el('button', { type: 'button', class: 'fab', title: 'Listen', 'aria-label': `Listen to ${first.book}` }, ic('play'));
            fab.addEventListener('click', event => { event.stopPropagation(); playBook(list); });
            return el('div', { class: 'tile clickable', onclick: () => openBook(key) },
                el('div', { class: 'cover' }, img(first.has_cover ? coverUrl(first.id) : null, ''), fab),
                el('div', { class: 't-title' }, first.book || 'Untitled book'),
                el('div', { class: 't-sub' }, [first.author || 'Unknown author', list.length > 1 ? plural(list.length, 'chapter') : null,
                    total ? fmtTime(total) : null, sent ? 'on iPod' : null].filter(Boolean).join(' · ')));
        });
        content.replaceChildren(el('div', { class: 'grid' }, tiles));
    }

    function renderPlaylists() {
        if (!playlists.length) {
            content.replaceChildren(el('div', { class: 'empty' }, el('span', { class: 'i big', icon: 'playlist' }),
                el('h3', {}, 'No playlists yet'),
                el('p', {}, 'Make one here, or tick songs in Songs or Albums and click “Add to playlist”.'),
                el('button', { type: 'button', class: 'btn primary', onclick: newPlaylist }, ic('plus'), 'New playlist')));
            return;
        }
        const q = $('library-filter').value.trim().toLowerCase();
        const shown = playlists.filter(p => !q || p.name.toLowerCase().includes(q));
        const tiles = shown.map(p => {
            const tracks = playlistTracks(p);
            const total = tracks.reduce((sum, t) => sum + (t.duration || 0), 0);
            const fab = el('button', { type: 'button', class: 'fab', title: 'Play', 'aria-label': `Play ${p.name}` }, ic('play'));
            fab.addEventListener('click', event => { event.stopPropagation(); if (tracks.length) Player.playTracks(tracks, 0); });
            return el('div', { class: 'tile clickable', onclick: () => openPlaylist(p.id) },
                el('div', { class: 'cover' }, mosaic(tracks), tracks.length ? fab : null),
                el('div', { class: 't-title' }, p.name),
                el('div', { class: 't-sub' }, [plural(tracks.length, 'song'), total ? fmtTime(total) : null].filter(Boolean).join(' · ')));
        });
        content.replaceChildren(shown.length ? el('div', { class: 'grid' }, tiles) : el('div', { class: 'empty' }, el('h3', {}, 'No playlists match')));
    }

    function newPlaylist() {
        PlaylistPicker.open([], p => { setMode('playlists'); openPlaylist(p.id); });
    }

    function closePlaylist() {
        playlistId = null;
        $('library-album-crumb').hidden = true;
        render();
    }

    function playlistCrumb() {
        const p = currentPlaylist();
        const crumb = $('library-album-crumb');
        const tracks = playlistTracks(p);
        const total = tracks.reduce((sum, t) => sum + (t.duration || 0), 0);
        crumb.replaceChildren(`${p.name} · ${plural(tracks.length, 'song')}${total ? ` · ${fmtTime(total)}` : ''}`,
            el('button', { type: 'button', class: 'btn small', disabled: !tracks.length, onclick: () => Player.playTracks(tracks, 0) }, ic('play'), 'Play'),
            el('button', { type: 'button', class: 'btn small primary', disabled: !tracks.length, onclick: () => sendPlaylistToIpod(p) }, ic('ipod'), 'Send playlist to iPod'),
            el('button', { type: 'button', class: 'btn small', onclick: () => renamePlaylist(p) }, 'Rename'),
            iconButton('trash', 'Delete playlist', () => deletePlaylist(p)),
            iconButton('stop', 'Back to all playlists', closePlaylist));
        crumb.hidden = false;
    }

    function openPlaylist(id) {
        playlistId = id;
        albumKey = bookKey = null;
        $('library-filter').value = '';
        render();
    }

    async function renamePlaylist(p) {
        const name = prompt('Rename playlist:', p.name);
        if (!name || !name.trim() || name.trim() === p.name) return;
        try {
            await api.post(`/api/playlists/${encodeURIComponent(p.id)}`, { name: name.trim() });
            await loadPlaylists();
        } catch (e) { toast(e.message, 'bad'); }
    }

    async function deletePlaylist(p) {
        if (!confirm(`Delete the playlist “${p.name}”? Your songs stay in your library.`)) return;
        try {
            await api.del(`/api/playlists/${encodeURIComponent(p.id)}`);
            playlistId = null;
            $('library-album-crumb').hidden = true;
            toast(`Deleted “${p.name}”`);
            await loadPlaylists();
        } catch (e) { toast(e.message, 'bad'); }
    }

    function sortedChapters(list) {
        const cmp = (a, b) => (a || '').localeCompare(b || '', undefined, { numeric: true });
        return [...list].sort((a, b) => a.track_number - b.track_number || cmp(a.rel_path, b.rel_path));
    }

    // Start a book at the first chapter you haven't finished.
    function playBook(list) {
        const chapters = sortedChapters(list);
        const resumeAt = Math.max(0, chapters.findIndex(t => !Player.isFinished(t.id)));
        Player.playTracks(chapters, resumeAt);
    }

    function openBook(key) {
        bookKey = key;
        const chapters = sortedChapters(library.filter(t => isBook(t) && bookOf(t) === key));
        const [author, book] = key.split('\u0000');
        const crumb = $('library-album-crumb');
        crumb.replaceChildren(`${book || 'Untitled book'}${author ? ` — ${author}` : ''}`,
            el('button', { type: 'button', class: 'btn small', onclick: () => playBook(chapters) }, ic('play'), 'Listen'),
            el('button', { type: 'button', class: 'btn small primary', onclick: () => sendToIpod(chapters.map(t => t.id)) }, ic('ipod'), 'Send book to iPod'),
            el('button', { type: 'button', class: 'btn small', onclick: () => Covers.open(chapters.map(t => t.id), book || 'Untitled book', [book, author].filter(Boolean).join(' ')) }, ic('file'), 'Cover'),
            iconButton('stop', 'Back to all audiobooks', () => { bookKey = null; crumb.hidden = true; render(); }));
        crumb.hidden = false;
        render();
    }

    async function upload(files) {
        if (!files.length) return;
        const guess = (files[0].name || '').replace(/\.[^.]+$/, '').replace(/^\d+[\s._-]*/, '');
        const book = prompt(`Title of this book (${plural(files.length, 'file')}):`, files.length === 1 ? guess : '');
        if (!book || !book.trim()) return;
        const form = new FormData();
        form.append('book', book.trim());
        for (const f of files) form.append('files', f);
        const size = [...files].reduce((sum, f) => sum + f.size, 0);
        toast(`Uploading “${book.trim()}” (${fmtBytes(size)})…`);
        try {
            const response = await fetch('/api/library/upload_audiobook', { method: 'POST', body: form });
            const data = await response.json().catch(() => ({}));
            if (!response.ok) throw new Error(data.error || response.statusText);
            toast(`Added “${data.book}”: ${plural(data.saved, 'file')}`, 'ok');
            await loadLibrary(true);
        } catch (e) {
            toast(`Upload failed: ${e.message}`, 'bad');
        }
    }

    function openAlbum(key) {
        albumKey = key;
        playlistId = null;
        setMode('songs');
        const [artist, album] = key.split('\u0000');
        const crumb = $('library-album-crumb');
        const albumTracks = () => library.filter(t => !isBook(t) && albumOf(t) === key).map(t => t.id);
        crumb.replaceChildren(`${album || 'Unknown album'} — ${artist || 'Unknown artist'}`,
            el('button', { type: 'button', class: 'btn small', onclick: () => Covers.open(albumTracks(), album || 'Unknown album', [album, artist].filter(Boolean).join(' ')) }, ic('file'), 'Cover'),
            iconButton('stop', 'Show all songs', () => { albumKey = null; crumb.hidden = true; render(); }));
        crumb.hidden = false;
        render();
    }

    function setMode(next) {
        mode = next;
        document.querySelectorAll('#library-mode button').forEach(b => b.classList.toggle('on', b.dataset.mode === mode));
        $('library-upload').hidden = mode !== 'books';
        $('library-new-playlist').hidden = mode !== 'playlists';
        $('library-sort').hidden = mode === 'books' || mode === 'playlists';
    }

    function render() {
        if (!libraryLoaded) {
            content.replaceChildren(el('div', { class: 'loading' }, el('div', { class: 'spinner' }), 'Reading your music folder…'));
            return;
        }
        if (playlistId && !currentPlaylist()) {  // deleted elsewhere
            playlistId = null;
            $('library-album-crumb').hidden = true;
        }
        const tracks = filtered();
        const songs = library.filter(t => !isBook(t));
        const books = new Set(library.filter(isBook).map(bookOf)).size;
        const total = songs.reduce((sum, t) => sum + (t.duration || 0), 0);
        const onIpod = songs.filter(t => t.on_ipod).length;
        $('library-sub').textContent = library.length
            ? [`${plural(songs.length, 'song')} · ${fmtTime(total)} · ${onIpod} sent to iPod`, books ? plural(books, 'audiobook') : null].filter(Boolean).join(' · ')
            : 'Everything you download shows up here.';
        if (mode === 'playlists' && playlistId === null) renderPlaylists();
        else if (mode === 'playlists') { playlistCrumb(); renderSongs(tracks); }
        else if (mode === 'albums' && albumKey === null) renderAlbums(tracks);
        else if (mode === 'books' && bookKey === null) renderBooks(tracks);
        else renderSongs(tracks);
        updateSelectionBar();
    }

    document.querySelectorAll('#library-mode button').forEach(b => b.addEventListener('click', () => {
        albumKey = null;
        bookKey = null;
        playlistId = null;
        $('library-album-crumb').hidden = true;
        setMode(b.dataset.mode);
        render();
    }));
    let filterTimer;
    $('library-filter').addEventListener('input', () => { clearTimeout(filterTimer); filterTimer = setTimeout(() => { limit = 300; render(); }, 120); });
    $('library-sort').addEventListener('change', render);
    $('library-not-on-ipod').addEventListener('change', render);
    $('library-rescan').addEventListener('click', async () => { await loadLibrary(true); toast('Library rescanned'); });
    $('sel-play').addEventListener('click', () => Player.playTracks(visible.filter(t => selected.has(t.id)), 0));
    $('sel-ipod').addEventListener('click', () => { sendToIpod([...selected]); selected.clear(); render(); });
    $('sel-export').addEventListener('click', () => exportForIpod([...selected]));
    $('sel-playlist').addEventListener('click', () => PlaylistPicker.open([...selected]));
    $('library-new-playlist').addEventListener('click', newPlaylist);
    $('sel-clear').addEventListener('click', () => { selected.clear(); render(); });
    $('library-upload').addEventListener('click', () => $('library-upload-input').click());
    $('library-upload-input').addEventListener('change', event => { upload([...event.target.files]); event.target.value = ''; });

    libraryListeners.push(() => { if (currentView === 'library') render(); });
    playlistListeners.push(() => { if (currentView === 'library') render(); });
    onShow.library = () => { render(); loadLibrary(); loadPlaylists(); };
    return { render };
})();

// ---------------------------------------------------------------- DOWNLOADS
const Downloads = (() => {
    const list = $('queue-list');
    const rows = new Map();

    function syncChips() {
        document.querySelectorAll('#queue-filters .chip').forEach(chip => chip.classList.toggle('on', !!OTS.config[chip.dataset.key]));
    }
    document.querySelectorAll('#queue-filters .chip').forEach(chip => chip.addEventListener('click', () => {
        updateSettings({ [chip.dataset.key]: !OTS.config[chip.dataset.key] });
        syncChips();
        render(Object.values(queue));
    }));

    function passes(item) {
        const s = item.item_status, c = OTS.config;
        if (s === 'Downloaded' || s === 'Already Exists') return c.download_queue_show_completed;
        if (s === 'Failed') return c.download_queue_show_failed;
        if (s === 'Cancelled' || s === 'Deleted') return c.download_queue_show_cancelled;
        if (s === 'Unavailable') return c.download_queue_show_unavailable;
        return c.download_queue_show_waiting;
    }

    function actionsFor(item) {
        const id = encodeURIComponent(item.local_id);
        const s = item.item_status;
        const nodes = [];
        if (item.library_id) {
            nodes.push(iconButton('play', 'Play', async () => {
                const track = await findTrack(item.library_id);
                if (track) Player.playTracks([track], 0); else toast('Still being indexed, try again in a moment');
            }));
            nodes.push(iconButton('ipod', 'Send to iPod', () => sendToIpod([item.library_id])));
        }
        if (!TERMINAL.includes(s)) nodes.push(iconButton('stop', 'Cancel', () => api.post(`/api/cancel/${id}`).then(pollQueue)));
        if (['Failed', 'Cancelled', 'Deleted'].includes(s)) nodes.push(iconButton('retry', 'Retry', () => api.post(`/api/retry/${id}`).then(pollQueue)));
        if (OTS.config.download_copy_btn && item.item_url) nodes.push(iconButton('link', 'Copy link', () => copyText(item.item_url)));
        if (['Downloaded', 'Already Exists'].includes(s)) {
            if (OTS.config.download_open_btn) {
                nodes.push(el('a', { class: 'icon-btn', href: `/api/download/${id}`, title: 'Save file', 'aria-label': 'Save file' }, ic('file')));
            }
            if (OTS.config.download_delete_btn) {
                nodes.push(iconButton('trash', 'Delete file', () => {
                    if (confirm(`Delete “${item.item_name}” from disk?`)) api.del(`/api/delete/${id}`).then(pollQueue);
                }));
            }
        }
        return nodes;
    }

    function signature(item) {
        return [item.item_status, item.library_id, OTS.config.download_copy_btn, OTS.config.download_open_btn, OTS.config.download_delete_btn].join('|');
    }

    function buildRow(item) {
        const status = el('span', { class: 'pill' });
        const error = el('div', { class: 't-err', hidden: true });
        const bar = el('div');
        const actions = el('div', { class: 'actions' });
        const context = item.parent_category === 'playlist' && item.playlist_name ? `from ${item.playlist_name}`
            : item.parent_category && item.parent_category !== 'track' ? `from ${item.parent_category}` : '';
        const row = el('div', { class: 'row-item' },
            OTS.config.show_download_thumbnails ? img(item.item_thumbnail) : el('div', { class: 'art' }),
            el('div', { class: 't-main' },
                el('div', { class: 't-title', title: item.item_name }, item.item_name),
                el('div', { class: 't-sub' }, item.item_by || '', context ? el('span', { class: 'sep' }, '·') : null, context,
                    el('span', { class: 'sep' }, '·'), serviceTag(item.item_service), el('span', { class: 'sep' }), status),
                error,
                el('div', { class: 'bar' }, bar)),
            actions);
        return { row, status, error, bar, actions, sig: null };
    }

    function update(ref, item) {
        const s = item.item_status || 'Waiting';
        const progress = TERMINAL.includes(s) ? (statusKind(s) === 'ok' ? 100 : 0) : (item.progress || 0);
        ref.status.className = `pill ${statusKind(s)}`;
        ref.status.textContent = s === 'Waiting' || TERMINAL.includes(s) ? s : `${s} · ${progress}%`;
        ref.bar.style.width = `${progress}%`;
        const reason = s === 'Failed' ? (item.item_error || '') : '';
        ref.error.textContent = reason;
        ref.error.title = reason;
        ref.error.hidden = !reason;
        ref.bar.parentNode.hidden = TERMINAL.includes(s) || s === 'Waiting';
        const sig = signature(item);
        if (ref.sig !== sig) {
            ref.actions.replaceChildren(...actionsFor(item));
            ref.sig = sig;
        }
    }

    function render(items) {
        const total = items.length;
        const done = items.filter(i => TERMINAL.includes(i.item_status)).length;
        const ok = items.filter(i => statusKind(i.item_status) === 'ok').length;
        const failed = items.filter(i => statusKind(i.item_status) === 'bad').length;
        const active = total - done;
        $('queue-sub').textContent = total
            ? `${active} in progress · ${ok} done${failed ? ` · ${failed} failed` : ''}`
            : 'Nothing queued. Find something in Search.';
        $('queue-overall-bar').style.width = total ? `${(done / total) * 100}%` : '0';

        const shown = items.filter(passes);
        const keep = new Set(shown.map(i => i.local_id));
        for (const [id, ref] of rows) if (!keep.has(id)) { ref.row.remove(); rows.delete(id); }
        if (!shown.length) {
            if (!list.querySelector('.empty')) {
                list.replaceChildren(el('div', { class: 'empty' }, el('span', { class: 'i big', icon: 'download' }),
                    el('h3', {}, total ? 'Nothing matches these filters' : 'No downloads yet'),
                    el('p', {}, total ? 'Switch on more filters above.' : 'Search for a song and press Download.')));
            }
            return;
        }
        list.querySelector('.empty')?.remove();
        let previous = null;
        for (const item of shown) {
            let ref = rows.get(item.local_id);
            if (!ref) { ref = buildRow(item); rows.set(item.local_id, ref); }
            update(ref, item);
            const expected = previous ? previous.nextSibling : list.firstChild;
            if (expected !== ref.row) list.insertBefore(ref.row, expected);
            previous = ref.row;
        }
    }

    document.querySelectorAll('[data-queue-action]').forEach(button => button.addEventListener('click', async () => {
        const action = button.dataset.queueAction;
        if (action === 'restart') {
            if (!confirm('Restart OnTheSpot? Unfinished downloads will be queued again.')) return;
            toast('Restarting…');
            api.post('/api/restart').catch(() => {});
            setTimeout(() => location.reload(), 5000);
            return;
        }
        try { await api.post(`/api/${action}`); pollQueue(); }
        catch (e) { toast(e.message, 'bad'); }
    }));

    queueListeners.push(items => { if (currentView === 'downloads') render(items); });
    syncChips();
    onShow.downloads = () => { render(Object.values(queue)); pollQueue(); };
    return {};
})();

// ---------------------------------------------------------------- IPOD

async function pollIpodStatus() {
    try { ipodStatus = await api.get('/api/ipod/status'); } catch (e) { return; }
    if (JSON.stringify(ipodStatus.ipods || []) !== JSON.stringify(ipodOwners)) setIpodOwners(ipodStatus.ipods);
    const connected = ipodStatus.mounted_ipods.length > 0 || ipodStatus.music_app_devices.length > 0 || (ipodStatus.usb_ipods || []).length > 0;
    $('nav-ipod-dot').hidden = !connected;
    if (currentView === 'ipod') Ipod.renderDevice();
}

let jobsTimer = null;
async function pollIpodJobs() {
    clearTimeout(jobsTimer);
    try { ipodJobs = await api.get('/api/ipod/jobs'); } catch (e) { return; }
    const running = ipodJobs.some(j => !['done', 'failed', 'waiting'].includes(j.status));
    const finishedNow = ipodJobs.filter(j => ['done', 'failed'].includes(j.status) && !seenJobs.has(j.job_id));
    if (!jobsPrimed) { finishedNow.forEach(j => seenJobs.add(j.job_id)); finishedNow.length = 0; jobsPrimed = true; }
    finishedNow.forEach(j => {
        seenJobs.add(j.job_id);
        if (j.status === 'failed') toast(`iPod: “${j.title}” failed: ${j.message}`, 'bad');
    });
    if (finishedNow.some(j => j.status === 'done')) {
        const done = finishedNow.filter(j => j.status === 'done');
        toast(done.length === 1 ? `“${done[0].title}”: ${done[0].message}` : `${done.length} songs sent to iPod`, 'ok');
        loadLibrary();
    }
    if (currentView === 'ipod') Ipod.renderJobs();
    jobsTimer = setTimeout(pollIpodJobs, running ? 1500 : 6000);
}

const Ipod = (() => {
    const JOB_LABEL = {
        queued: 'Queued', converting: 'Converting', adding: 'Adding to Music', copying: 'Copying to iPod',
        waiting: 'Waiting for Mac', transferring: 'Transferring', done: 'Done', failed: 'Failed',
    };

    function setupCommand() {
        const origin = location.origin;
        const login = OTS.config.use_webui_login ? ' --username YOUR_USER --password YOUR_PASSWORD' : '';
        return `curl -fsSL ${origin}/ipod-agent.py -o /tmp/onthespot-ipod-agent.py && python3 /tmp/onthespot-ipod-agent.py --server ${origin}${login} --install`;
    }

    // What the iPod card should say, for both ways of working.
    function deviceState(s) {
        const agentMode = s.mode === 'agent';
        const agent = s.agent || {};
        const mounted = s.mounted_ipods[0];
        const musicDevice = s.music_app_devices[0];
        const rockbox = s.mounted_ipods.find(m => m.rockbox);
        const where = agentMode ? (agent.hostname || 'your Mac') : 'this Mac';
        if (agentMode && !agent.connected) {
            return { connected: false, setup: true, title: 'Connect your Mac',
                text: 'Run this once in Terminal on the Mac your iPod plugs into. It installs a small helper that starts at login and puts songs you send onto the iPod.' };
        }
        if (rockbox) return { connected: true, ready: true, device: rockbox, title: rockbox.name, text: `Rockbox · plugged into ${where}` };
        if (musicDevice) return { connected: true, ready: true, device: mounted, title: musicDevice.name, text: `Plugged into ${where} · ready` };
        if (s.finder_sync) {
            // Current macOS: iPods appear only in Finder, which syncs Music's OnTheSpot folder onto them.
            const usb = (s.usb_ipods || [])[0];
            if (usb || mounted) {
                const owner = usb && usb.owner;
                return { connected: true, ready: true, device: mounted, title: owner ? `${owner.name}'s iPod` : mounted ? mounted.name : (usb.name || 'iPod'),
                    text: `${owner ? `${usb.name || 'iPod'} · ` : ''}Plugged into ${where} · updates through Finder`,
                    finderHelp: true, owner, unclaimed: usb && !owner && ipodOwners.length ? usb : null };
            }
            return { connected: false, title: 'No iPod plugged in', finderHelp: true,
                text: `Songs you send go into the “OnTheSpot” folder in Music on ${where}. Finder copies them onto the iPod next time you plug it in.` };
        }
        if (mounted && s.music_app_running) {
            return { connected: true, device: mounted, title: mounted.name, text: `Plugged into ${where}`,
                notice: 'Music can\'t see this iPod as a device yet. In Finder, select the iPod and turn on “Manually manage music, movies and TV shows”, then click Apply.' };
        }
        if (mounted) return { connected: true, device: mounted, title: mounted.name, text: agentMode ? `Plugged into ${where} · opening Music…` : `Plugged into ${where} · open Music to send songs` };
        return { connected: false, title: 'No iPod connected',
            text: agentMode ? `Your Mac (${where}) is connected. Plug in your iPod and songs you've sent will transfer automatically.`
                            : (s.music_app_running ? 'Plug in your iPod. It will show up here once Music sees it.' : 'Plug in your iPod and open Music.') };
    }

    function renderDevice() {
        const s = ipodStatus;
        const card = $('ipod-device');
        if (!s) { card.replaceChildren(el('div', { class: 'loading' }, el('div', { class: 'spinner' }), 'Looking for your iPod…')); return; }
        const state = deviceState(s);
        const info = el('div', { class: 'info' }, el('h2', {}, state.title), el('p', {}, state.text));
        const device = state.device;
        if (device && device.total) {
            const used = device.total - device.free;
            info.append(el('div', { class: 'capacity' },
                el('div', { class: 'bar' }, el('div', { style: `width:${(used / device.total) * 100}%` })),
                el('small', {}, `${fmtBytes(device.free)} free of ${fmtBytes(device.total)}`)));
            if (s.mode === 'local') info.append(el('button', { type: 'button', class: 'btn', onclick: () => eject(device.mount) }, ic('eject'), 'Eject'));
        }
        if (state.setup) {
            const command = setupCommand();
            info.append(el('pre', { class: 'command' }, command),
                el('div', { class: 'head-actions' },
                    el('button', { type: 'button', class: 'btn primary', onclick: () => navigator.clipboard.writeText(command).then(() => toast('Copied. Paste it into Terminal on your Mac.')) }, ic('link'), 'Copy command')),
                el('p', {}, el('small', {}, OTS.config.use_webui_login ? 'Replace YOUR_USER and YOUR_PASSWORD with your web UI login. ' : '',
                    'Songs you send before then wait here.')));
        }
        if (state.notice) info.append(el('div', { class: 'notice' }, state.notice));
        if (state.unclaimed) {
            const usb = state.unclaimed;
            info.append(el('div', { class: 'notice' }, 'Whose iPod is this? ',
                ...ipodOwners.map(o => el('button', { type: 'button', class: 'btn small', onclick: () => claim(o, usb) }, o.name))));
        }
        if (state.finderHelp) {
            const owner = state.owner;
            const folder = owner ? `the “${owner.name}” folder inside “OnTheSpot”` : ipodOwners.length
                ? 'the folder of whoever owns this iPod, inside “OnTheSpot”' : 'the “OnTheSpot” folder';
            info.append(el('details', { class: 'notice' }, el('summary', {}, 'Set up Finder sync (once for each iPod)'),
                el('ol', {},
                    el('li', {}, 'Plug in the iPod and select it in the Finder sidebar.'),
                    el('li', {}, 'On the General tab, turn off “Manually manage music, movies and TV shows”. For a small iPod, also tick “Convert higher bit rate songs to 128 kbps AAC”.'),
                    el('li', {}, `On the Music tab, turn on “Sync music onto your iPod”, choose “Selected artists, albums, genres and playlists”, and under Playlists tick only ${folder}. (It appears once you've sent a song.)`),
                    el('li', {}, 'Click Apply. From then on the iPod updates whenever you plug it in, or when you click Sync.')),
                el('p', {}, el('strong', {}, 'Heads up: '), 'the first sync replaces the music on the iPod with what\'s in the synced playlists. Anything that\'s only on the iPod is removed.')));
        }
        if (!s.ffmpeg_available) info.append(el('div', { class: 'notice' }, 'ffmpeg wasn\'t found, so FLAC, OGG and Opus files can\'t be converted for the iPod.'));
        card.replaceChildren(el('div', { class: `ipod-graphic ${state.connected ? '' : 'off'}` }, el('div', { class: 'screen' }), el('div', { class: 'wheel' })), info);
        renderSteps();
        renderOwners();
    }

    function renderSteps() {
        const s = ipodStatus;
        const playlist = OTS.config.ipod_playlist_name || 'OnTheSpot';
        const perPerson = ipodOwners.length > 0;
        const agentMode = s && s.mode === 'agent';
        const steps = [
            ['Find it. ', 'Search and download the songs you want.'],
            ['Listen. ', 'Play them in your Library to check they\'re right.'],
            ['Send to iPod. ', agentMode
                ? 'The helper on your Mac picks them up within a few seconds. FLAC, OGG and Opus are converted to AAC first.'
                : `FLAC, OGG and Opus are converted to AAC first.`],
            ['On the iPod. ', perPerson
                ? `Each iPod has its own folder inside “OnTheSpot” in Music on your Mac (${ipodOwners.map(o => `“${o.name}”`).join(', ')}), holding its music, audiobooks and playlists. Finder copies each folder onto its iPod when it syncs.`
                : `Songs land in a “${playlist}” playlist (and your own playlists) inside an “OnTheSpot” folder in Music on your Mac, and Finder copies them onto the iPod when it syncs. With Rockbox, files are copied straight to the iPod's Music folder.`],
        ];
        $('ipod-steps').replaceChildren(...steps.map(([b, t]) => el('li', {}, el('strong', {}, b), t)));
        $('ipod-steps').append(el('li', { style: 'list-style:none;margin-left:-20px' }, el('small', {},
            'The first time, macOS asks whether ', agentMode ? 'Python' : 'OnTheSpot', ' may control Music and use removable volumes. Choose OK.')));
    }

    function renderPending() {
        const pending = library.filter(t => !t.on_ipod);
        $('ipod-send-new').disabled = pending.length === 0;
        $('ipod-send-new').dataset.count = pending.length;
        const box = $('ipod-pending');
        if (!libraryLoaded) { box.replaceChildren(el('div', { class: 'loading' }, el('div', { class: 'spinner' }), 'Loading…')); return; }
        if (!pending.length) {
            box.replaceChildren(el('div', { class: 'empty', style: 'padding:24px' }, el('p', {}, library.length ? 'Everything in your library has been sent.' : 'Download some songs first.')));
            return;
        }
        const shown = pending.slice(0, 8);
        box.replaceChildren(...shown.map(t => el('div', { class: 'row-item' },
            img(t.has_cover ? coverUrl(t.id) : null),
            el('div', { class: 't-main' }, el('div', { class: 't-title' }, t.title), el('div', { class: 't-sub' }, [t.artist, t.album].filter(Boolean).join(' · '))),
            el('div', { class: 'actions' },
                iconButton('play', 'Play', () => Player.playTracks(pending, pending.indexOf(t))),
                iconButton('ipod', 'Send to iPod', () => sendToIpod([t.id]))))));
        if (pending.length > shown.length) {
            box.append(el('div', { class: 't-sub', style: 'padding:8px 10px' }, `and ${pending.length - shown.length} more. `,
                el('a', { href: '/library', onclick: e => { e.preventDefault(); $('library-not-on-ipod').checked = true; navigate('library'); } }, 'See them in Library')));
        }
    }

    function renderJobs() {
        const box = $('ipod-jobs');
        if (!ipodJobs.length) {
            box.replaceChildren(el('div', { class: 'empty', style: 'padding:24px' }, el('p', {}, 'Nothing sent yet.')));
            return;
        }
        box.replaceChildren(...ipodJobs.map(j => {
            const kind = j.status === 'done' ? 'ok' : j.status === 'failed' ? 'bad' : 'active';
            return el('div', { class: 'row-item' },
                img(coverUrl(j.track_id)),
                el('div', { class: 't-main' }, el('div', { class: 't-title' }, j.title),
                    el('div', { class: 't-sub', title: j.message }, [j.ipod_name ? `For ${j.ipod_name}` : null, j.message || j.artist].filter(Boolean).join(' · '))),
                el('div', { class: 'actions' },
                    el('span', { class: `pill ${kind}` }, JOB_LABEL[j.status] || j.status),
                    ['waiting', 'queued'].includes(j.status)
                        ? iconButton('stop', 'Cancel', () => api.post(`/api/ipod/cancel/${encodeURIComponent(j.job_id)}`).then(pollIpodJobs))
                        : null));
        }));
    }

    function renderOwners() {
        const box = $('ipod-owners');
        document.querySelectorAll('[data-shared-only]').forEach(row => { row.hidden = ipodOwners.length > 0; });
        if (!ipodOwners.length) {
            box.replaceChildren(el('div', { class: 'empty', style: 'padding:16px' }, el('p', {},
                'No iPods added, so everything goes to one shared set of playlists. Add an iPod for each person to send them different music.')));
            return;
        }
        const plugged = pluggedInOwners();
        box.replaceChildren(...ipodOwners.map(o => el('div', { class: 'row-item' },
            el('div', { class: 'choice-icon' }, ic('ipod')),
            el('div', { class: 't-main' }, el('div', { class: 't-title' }, `${o.name}'s iPod`, plugged.has(o.id) ? el('span', { class: 'pill ok', style: 'margin-left:8px' }, 'Plugged in') : null),
                el('div', { class: 't-sub' }, [`Music: ${o.music_playlist}`, `Audiobooks: ${o.audiobook_playlist}`, o.serial ? null : 'not linked to an iPod yet'].filter(Boolean).join(' · '))),
            el('div', { class: 'actions' },
                iconButton('settings', 'Edit', () => openEditor(o)),
                iconButton('trash', 'Remove', () => remove(o))))));
    }

    let editing = null;
    function openEditor(owner = null) {
        editing = owner;
        $('ipod-edit-title').textContent = owner ? `${owner.name}'s iPod` : 'Add iPod';
        $('ipod-edit-name').value = owner ? owner.name : '';
        $('ipod-edit-music').value = owner ? owner.music_playlist : '';
        $('ipod-edit-audiobooks').value = owner ? owner.audiobook_playlist : '';
        updatePlaceholders();
        const usb = (ipodStatus && ipodStatus.usb_ipods) || [];
        const options = [el('option', { value: '' }, 'Not linked')];
        if (owner && owner.serial && !usb.some(u => u.serial === owner.serial)) options.push(el('option', { value: owner.serial }, 'The iPod it\'s linked to now'));
        usb.forEach(u => options.push(el('option', { value: u.serial },
            `${u.name || 'iPod'} plugged in now${u.owner && (!owner || u.owner.id !== owner.id) ? ` (${u.owner.name}'s)` : ''}`)));
        $('ipod-edit-serial').replaceChildren(...options);
        $('ipod-edit-serial').value = owner ? owner.serial || '' : (usb.find(u => !u.owner) || {}).serial || '';
        $('ipod-edit-dialog').showModal();
        $('ipod-edit-name').focus();
    }
    function updatePlaceholders() {
        const name = $('ipod-edit-name').value.trim() || 'Albie';
        $('ipod-edit-music').placeholder = `${name}'s Music`;
        $('ipod-edit-audiobooks').placeholder = `${name}'s Audiobooks`;
    }
    $('ipod-edit-name').addEventListener('input', updatePlaceholders);
    $('ipod-edit-form').addEventListener('submit', async e => {
        e.preventDefault();
        const body = { name: $('ipod-edit-name').value, music_playlist: $('ipod-edit-music').value,
                       audiobook_playlist: $('ipod-edit-audiobooks').value, serial: $('ipod-edit-serial').value };
        try {
            const saved = await api.post(editing ? `/api/ipods/${encodeURIComponent(editing.id)}` : '/api/ipods', body);
            $('ipod-edit-dialog').close();
            toast(editing ? `Saved ${saved.name}'s iPod` : `Added ${saved.name}'s iPod. Songs for it go in the “${saved.name}” folder in Music.`, 'ok');
            await loadIpodOwners();
            pollIpodStatus();
        } catch (err) { toast(err.message, 'bad'); }
    });
    async function remove(owner) {
        if (!confirm(`Remove ${owner.name}'s iPod? Its folder and playlists in Music stay as they are.`)) return;
        try {
            await api.del(`/api/ipods/${encodeURIComponent(owner.id)}`);
            await loadIpodOwners();
            pollIpodStatus();
        } catch (e) { toast(`Couldn't remove it: ${e.message}`, 'bad'); }
    }
    async function claim(owner, usb) {
        try {
            await api.post(`/api/ipods/${encodeURIComponent(owner.id)}`, { serial: usb.serial });
            toast(`This is now ${owner.name}'s iPod`, 'ok');
            await loadIpodOwners();
            pollIpodStatus();
        } catch (e) { toast(e.message, 'bad'); }
    }
    $('ipod-add').addEventListener('click', () => openEditor());
    ipodOwnerListeners.push(() => { if (currentView === 'ipod') renderDevice(); });

    async function eject(mount) {
        try {
            await api.post('/api/ipod/eject', { mount });
            toast('iPod ejected. You can unplug it now.', 'ok');
            pollIpodStatus();
        } catch (e) { toast(`Couldn't eject: ${e.message}`, 'bad'); }
    }

    $('ipod-send-new').addEventListener('click', () => {
        const ids = library.filter(t => !t.on_ipod).map(t => t.id);
        if (ids.length > 25 && !confirm(`Send ${ids.length} songs to your iPod?`)) return;
        sendToIpod(ids);
    });
    $('ipod-clear-jobs').addEventListener('click', async () => { await api.post('/api/ipod/clear_jobs'); pollIpodJobs(); });

    document.querySelectorAll('[data-setting]').forEach(input => {
        const key = input.id;
        if (input.type === 'checkbox') input.checked = !!OTS.config[key]; else input.value = OTS.config[key] ?? '';
        input.addEventListener('change', () => {
            updateSettings({ [key]: input.type === 'checkbox' ? input.checked : input.value.trim() }, false);
            renderSteps();
        });
    });

    libraryListeners.push(() => { if (currentView === 'ipod') renderPending(); });
    onShow.ipod = () => { renderDevice(); renderPending(); renderJobs(); pollIpodStatus(); pollIpodJobs(); loadLibrary(); };
    return { renderDevice, renderJobs };
})();

// ---------------------------------------------------------------- PLAYER
const Player = (() => {
    const audio = $('audio');
    let tracks = [];
    let index = -1;
    let shuffle = localStorage.getItem('ots-shuffle') === '1';
    let repeat = localStorage.getItem('ots-repeat') || 'off'; // off | all | one
    let seeking = false;

    const current = () => tracks[index];
    const posKey = id => `ots-pos-${id}`;
    const isFinished = id => localStorage.getItem(posKey(id)) === 'done';
    let lastSaved = 0;
    let resumeReady = false;  // don't save positions until a chapter's saved place has been restored

    function playTracks(list, start = 0) {
        if (!list || !list.length) return;
        tracks = list.slice();
        load(Math.max(0, Math.min(start, tracks.length - 1)), true);
    }

    function load(i, autoplay) {
        index = i;
        const t = current();
        if (!t) return;
        resumeReady = false;
        audio.src = `/api/library/stream/${encodeURIComponent(t.id)}`;
        $('player-title').textContent = t.title;
        $('player-artist').textContent = [t.artist, t.album].filter(Boolean).join(' — ') || 'Unknown artist';
        $('player-art').src = t.has_cover ? coverUrl(t.id) : '/icons/onthespot.png';
        $('player-ipod').disabled = false;
        $('player-duration').textContent = fmtTime(t.duration);
        document.title = `${t.title} · OnTheSpot`;
        if ('mediaSession' in navigator) {
            navigator.mediaSession.metadata = new MediaMetadata({
                title: t.title, artist: t.artist, album: t.album,
                artwork: t.has_cover ? [{ src: coverUrl(t.id), sizes: '512x512' }] : [],
            });
        }
        if (autoplay) audio.play().catch(() => {});
        markPlaying();
    }

    function toggle() {
        if (!current()) {
            const list = library.length ? library : [];
            if (list.length) playTracks(list, 0); else toast('Download something first, then play it from your Library');
            return;
        }
        audio.paused ? audio.play().catch(() => {}) : audio.pause();
    }

    function next(auto = false) {
        if (!tracks.length) return;
        if (auto && repeat === 'one') { audio.currentTime = 0; audio.play(); return; }
        let i;
        if (shuffle && tracks.length > 1) {
            do { i = Math.floor(Math.random() * tracks.length); } while (i === index);
        } else {
            i = index + 1;
            if (i >= tracks.length) {
                if (repeat === 'all' || !auto) i = 0;
                else { audio.pause(); audio.currentTime = 0; return; }
            }
        }
        load(i, true);
    }

    function prev() {
        if (!tracks.length) return;
        if (audio.currentTime > 3) { audio.currentTime = 0; return; }
        load(index - 1 < 0 ? tracks.length - 1 : index - 1, true);
    }

    function markPlaying() {
        const id = current()?.id;
        document.querySelectorAll('.songs tbody tr').forEach(row => {
            const playing = row.dataset.id === id;
            row.classList.toggle('playing', playing);
            const btn = row.querySelector('.play-over');
            if (btn) setIcon(btn, playing && !audio.paused ? 'pause' : 'play');
        });
    }

    function syncModes() {
        $('player-shuffle').classList.toggle('on', shuffle);
        $('player-repeat').classList.toggle('on', repeat !== 'off');
        setIcon($('player-repeat'), repeat === 'one' ? 'repeat1' : 'repeat');
        $('player-repeat').title = { off: 'Repeat', all: 'Repeat all', one: 'Repeat one' }[repeat];
    }

    function setVolume(v) {
        audio.volume = Math.max(0, Math.min(1, v));
        $('player-volume').value = Math.round(audio.volume * 100);
        localStorage.setItem('ots-volume', audio.volume);
        setIcon($('player-mute'), audio.muted || audio.volume === 0 ? 'mute' : 'volume');
    }

    // Library rows' play overlay toggles pause when it's the current song.
    document.addEventListener('click', event => {
        const btn = event.target.closest('.songs tr.playing .play-over');
        if (btn) { event.stopImmediatePropagation(); toggle(); }
    }, true);

    audio.addEventListener('play', () => { setIcon($('player-play'), 'pause'); markPlaying(); });
    audio.addEventListener('pause', () => { setIcon($('player-play'), 'play'); markPlaying(); });
    audio.addEventListener('ended', () => {
        if (current()?.kind === 'audiobook') localStorage.setItem(posKey(current().id), 'done');
        next(true);
    });
    audio.addEventListener('loadedmetadata', () => {
        $('player-duration').textContent = fmtTime(audio.duration);
        const t = current();
        const saved = t && t.kind === 'audiobook' ? parseFloat(localStorage.getItem(posKey(t.id))) : NaN;
        if (saved > 5 && saved < audio.duration - 5) {
            audio.currentTime = saved;
            toast(`Picking up “${t.title}” at ${fmtTime(saved)}`);
        }
        lastSaved = audio.currentTime;
        resumeReady = true;
    });
    audio.addEventListener('timeupdate', () => {
        const t = current();
        if (resumeReady && t && t.kind === 'audiobook' && audio.currentTime > 5 && Math.abs(audio.currentTime - lastSaved) >= 5) {
            lastSaved = audio.currentTime;
            localStorage.setItem(posKey(t.id), String(audio.currentTime));
        }
        if (seeking || !audio.duration) return;
        $('player-seek').value = Math.round((audio.currentTime / audio.duration) * 1000);
        $('player-time').textContent = fmtTime(audio.currentTime);
    });
    audio.addEventListener('error', () => {
        const t = current();
        if (t) toast(`This browser can't play “${t.title}” (${t.format.toUpperCase()}).`, 'bad');
    });

    $('player-play').addEventListener('click', toggle);
    $('player-next').addEventListener('click', () => next(false));
    $('player-prev').addEventListener('click', prev);
    $('player-shuffle').addEventListener('click', () => { shuffle = !shuffle; localStorage.setItem('ots-shuffle', shuffle ? '1' : '0'); syncModes(); });
    $('player-repeat').addEventListener('click', () => {
        repeat = { off: 'all', all: 'one', one: 'off' }[repeat];
        localStorage.setItem('ots-repeat', repeat);
        syncModes();
    });
    $('player-seek').addEventListener('input', () => {
        seeking = true;
        if (audio.duration) $('player-time').textContent = fmtTime((audio.duration * $('player-seek').value) / 1000);
    });
    $('player-seek').addEventListener('change', () => {
        if (audio.duration) audio.currentTime = (audio.duration * $('player-seek').value) / 1000;
        seeking = false;
    });
    $('player-volume').addEventListener('input', () => { audio.muted = false; setVolume($('player-volume').value / 100); });
    $('player-mute').addEventListener('click', () => { audio.muted = !audio.muted; setIcon($('player-mute'), audio.muted ? 'mute' : 'volume'); });
    $('player-ipod').addEventListener('click', () => { if (current()) sendToIpod([current().id]); });

    if ('mediaSession' in navigator) {
        navigator.mediaSession.setActionHandler('play', () => audio.play());
        navigator.mediaSession.setActionHandler('pause', () => audio.pause());
        navigator.mediaSession.setActionHandler('nexttrack', () => next(false));
        navigator.mediaSession.setActionHandler('previoustrack', prev);
    }

    setVolume(parseFloat(localStorage.getItem('ots-volume') ?? '0.8'));
    syncModes();
    return { playTracks, toggle, next, prev, markPlaying, isFinished };
})();

// ---------------------------------------------------------------- settings / about
$('settings-save').addEventListener('click', () => {
    if (typeof returnSettingsData === 'function') {
        updateSettings(returnSettingsData(), false);
    }
});
onShow.settings = () => { if (typeof handleServiceChange === 'function') handleServiceChange(); };
$('about-clear-cache').addEventListener('click', async () => {
    try { await api.del('/api/clear_cache'); toast('Cache cleared', 'ok'); }
    catch (e) { toast(`Couldn't clear cache: ${e.message}`, 'bad'); }
});

// ---------------------------------------------------------------- global wiring
document.addEventListener('click', event => {
    const link = event.target.closest('a[data-nav]');
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    navigate(link.dataset.nav);
});

$('global-search-form').addEventListener('submit', event => {
    event.preventDefault();
    Search.run($('global-search').value);
});

document.addEventListener('keydown', event => {
    const typing = event.target.closest('input, textarea, select, [contenteditable]');
    if (event.key === '/' && !typing) {
        event.preventDefault();
        $('global-search').focus();
        $('global-search').select();
    } else if (event.key === ' ' && !typing && !event.target.closest('button, a')) {
        event.preventDefault();
        Player.toggle();
    } else if (event.key === 'Escape' && event.target === $('global-search')) {
        $('global-search').blur();
    }
});

hydrateIcons();
history.replaceState({ view: OTS.view }, '', `/${OTS.view}`);
navigate(OTS.view, false);
pollQueue();
setInterval(pollQueue, 2000);
pollIpodStatus();
let statusTick = 0;
setInterval(() => {
    statusTick += 1;
    if (!document.hidden && (currentView === 'ipod' || statusTick % 3 === 0)) pollIpodStatus();
}, 5000);
pollIpodJobs();
loadLibrary();
setInterval(() => { if (!document.hidden && ['library', 'ipod'].includes(currentView)) loadLibrary(); }, 20000);
