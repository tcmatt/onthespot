import linecache
import logging
import os
import sys
import tracemalloc
from functools import wraps
from logging.handlers import RotatingFileHandler
from threading import Lock
from .otsconfig import config

log_formatter = logging.Formatter(
    '[%(asctime)s :: %(name)s :: %(pathname)s -> %(lineno)s:%(funcName)20s() :: %(levelname)s] -> %(message)s'
)
log_handler = RotatingFileHandler(config.get("_log_file"),
                                  mode='a',
                                  maxBytes=(5 * 1024 * 1024),
                                  backupCount=2,
                                  encoding='utf-8',
                                  delay=0)
stdout_handler = logging.StreamHandler(sys.stdout)
log_handler.setFormatter(log_formatter)
stdout_handler.setFormatter(log_formatter)

account_pool = []
temp_download_path = []
parsing = {}
pending = {}
download_queue = {}
parsing_lock = Lock()
pending_lock = Lock()
download_queue_lock = Lock()

init_tray = False

# How many times to try fetching an item's details before showing it as Failed.
METADATA_ATTEMPTS = 3


def _friendly_name(item):
    item_id = str(item.get('item_id') or '')
    if item_id.startswith('http'):
        slug = item_id.rstrip('/').rsplit('/', 1)[-1].split('?')[0]
        return slug.replace('-', ' ').strip().title() or item_id
    return f"{item.get('item_service', '').replace('_', ' ').title()} {item.get('item_type', 'item')} {item_id}".strip()


def mark_metadata_failed(local_id, item, error):
    """Show an item whose details couldn't be fetched as Failed, instead of retrying it forever."""
    item_id = str(item.get('item_id') or '')
    with download_queue_lock:
        download_queue[local_id] = {
            'local_id': local_id,
            'available': False,  # "claimed": download workers never pick it up; Retry re-fetches details
            'item_service': item.get('item_service'),
            'item_type': item.get('item_type'),
            'item_id': item.get('item_id'),
            'item_status': 'Failed',
            'file_path': None,
            'item_name': _friendly_name(item),
            'item_by': '',
            'parent_category': item.get('parent_category'),
            'playlist_name': item.get('playlist_name'),
            'playlist_by': item.get('playlist_by'),
            'playlist_number': item.get('playlist_number'),
            'item_thumbnail': '',
            'item_url': item.get('item_url') or (item_id if item_id.startswith('http') else ''),
            'progress': 0,
            'item_error': f"Couldn't get this item's details: {str(error)[:300]}",
            'pending_item': {k: v for k, v in item.items() if k != 'attempts'},
        }


def requeue_metadata_failure(local_id):
    """Send an item from mark_metadata_failed back to have its details fetched again.
    Returns False for ordinary queue items. Call without holding download_queue_lock."""
    with download_queue_lock:
        entry = download_queue.get(local_id)
        if not entry or not entry.get('pending_item'):
            return False
        del download_queue[local_id]
    with pending_lock:
        pending[local_id] = dict(entry['pending_item'])
    return True


def set_init_tray(value):
    global init_tray
    init_tray = value


def get_init_tray():
    return init_tray


loglevel = int(os.environ.get("LOG_LEVEL", 20))


def get_logger(name):
    logger = logging.getLogger(name)
    logger.addHandler(log_handler)
    logger.addHandler(stdout_handler)
    logger.setLevel(loglevel)
    return logger


logger_ = get_logger("runtimedata")


def handle_exception(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    logger_.critical("Uncaught exception", exc_info=(exc_type, exc_value, exc_traceback))


sys.excepthook = handle_exception

def log_function_memory(wrap_func):
    tracemalloc.start()
    top_limit = 10
    def display_top(snapshot, snapshot_log_prefix, key_type='lineno'):
        snapshot = snapshot.filter_traces((
            tracemalloc.Filter(False, "<frozen importlib._bootstrap>"),
            tracemalloc.Filter(False, "<unknown>"),
        ))
        top_stats = snapshot.statistics(key_type)

        logger_.debug(f"{snapshot_log_prefix} Top {top_limit} lines")
        for index, stat in enumerate(top_stats[:top_limit], 1):
            frame = stat.traceback[0]
            logger_.debug("#%s: %s:%s: %.1f KiB"
                % (index, frame.filename, frame.lineno, stat.size / 1024))
            line = linecache.getline(frame.filename, frame.lineno).strip()
            if line:
                logger_.debug(f"{snapshot_log_prefix} -- {line}"  )

        other = top_stats[top_limit:]
        if other:
            size = sum(stat.size for stat in other)
            logger_.debug("%s other: %.1f KiB" % (len(other), size / 1024))
        total = sum(stat.size for stat in top_stats)
        logger_.debug("Total allocated size: %.1f KiB" % (total / 1024))

    @wraps(wrap_func)
    def snapshot_function_call(*args, **kwargs):
        prefix = f"{wrap_func.__name__}: "
        before_func = tracemalloc.take_snapshot()
        logger_.debug(f"Snapshotting before {wrap_func.__name__} call")
        ret_val = wrap_func(*args, **kwargs)
        display_top(before_func, prefix)
        logger_.debug(f"Snapshotting after {wrap_func.__name__} call")
        after_func = tracemalloc.take_snapshot()
        display_top(after_func, prefix)
        top_stats = after_func.compare_to(before_func, 'lineno')
        logger_.debug(f"{prefix} Top {top_limit} differences")
        for stat in top_stats[:10]:
            logger_.debug(f"{prefix}{stat}")
        return ret_val
    return snapshot_function_call
