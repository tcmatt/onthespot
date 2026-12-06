#!/bin/sh
# Run OnTheSpot as PUID:PGID (e.g. 99:100 = nobody:users on Unraid) so downloaded files get the
# same owner as the rest of your shares. Without PUID it runs as root, as before.
set -e
PUID="${PUID:-0}"
PGID="${PGID:-0}"
umask "${UMASK:-022}"

if [ "$PUID" != "0" ]; then
    # The app keeps its settings and cache under /root; hand those to the app's user.
    mkdir -p /root/.config/onthespot /root/.cache
    chown "$PUID:$PGID" /root /root/.config /root/.cache
    chown -R "$PUID:$PGID" /root/.config/onthespot /root/.cache
    for dir in /root/Music /root/Videos /root/Audiobooks; do
        [ -d "$dir" ] && chown "$PUID:$PGID" "$dir"
    done
    exec setpriv --reuid="$PUID" --regid="$PGID" --clear-groups --inh-caps=-all env HOME=/root "$@"
fi
exec "$@"
