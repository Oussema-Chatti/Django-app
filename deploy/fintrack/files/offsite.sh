#!/bin/sh
# Copies finished backups to another provider with rclone. It never deletes
# anything at the destination.
#
#   offsite.sh once      copy now
#   offsite.sh loop      copy every 5 minutes
#   offsite.sh healthy   succeed only if a copy worked in the last hour
set -eu

case "${1:-}" in
once)
    rclone copy "${BACKUP_DIR:-/backups}" "$OFFSITE_DESTINATION" \
        --include 'fintrack-*.dump'
    touch /tmp/copied
    ;;
loop)
    trap 'exit 0' TERM INT
    while true; do
        sh "$0" once || echo "Off-site copy failed; trying again in 5 minutes" >&2
        sleep 300 &
        wait $!
    done
    ;;
healthy)
    [ -n "$(find /tmp/copied -mmin -60)" ]
    ;;
*)
    echo "Usage: offsite.sh once|loop|healthy" >&2
    exit 2
    ;;
esac
