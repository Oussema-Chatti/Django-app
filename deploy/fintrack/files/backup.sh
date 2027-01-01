#!/bin/sh
# Backs up PostgreSQL. Used by Docker Compose and by the Helm chart.
#
#   backup.sh once      take one backup now
#   backup.sh loop      take one whenever the newest is too old
#   backup.sh healthy   succeed only if a recent backup exists
set -eu
umask 077

dir="${BACKUP_DIR:-/backups}"
interval_minutes=$((${BACKUP_INTERVAL_HOURS:-24} * 60))
keep_days="${BACKUP_KEEP_DAYS:-14}"

export PGHOST="${POSTGRES_HOST:-db}"
export PGPORT="${POSTGRES_PORT:-5432}"
export PGUSER="$POSTGRES_USER"
export PGPASSWORD="$POSTGRES_PASSWORD"
export PGDATABASE="$POSTGRES_DB"

newer_than() {
    [ -n "$(find "$dir" -name 'fintrack-*.dump' -mmin "-$1")" ]
}

case "${1:-}" in
once)
    file="$dir/fintrack-$(date -u +%Y%m%dT%H%M%SZ).dump"
    trap 'rm -f "$file.partial"' EXIT
    # Left behind if an earlier backup was killed part-way.
    find "$dir" -name 'fintrack-*.partial' -mmin +60 -exec rm -f {} +
    # On a new server, this can start before PostgreSQL does.
    for _ in $(seq 30); do
        pg_isready --quiet && break
        sleep 2
    done
    pg_dump --format=custom --no-owner --no-privileges --file="$file.partial"
    # Read the whole archive back before trusting it.
    pg_restore --file=/dev/null "$file.partial"
    mv "$file.partial" "$file"
    echo "Backup written: $file"
    # Reached only after a good backup, so old ones survive while backups fail.
    find "$dir" -name 'fintrack-*.dump' -mtime "+$keep_days" -exec rm -f {} +
    ;;
loop)
    trap 'exit 0' TERM INT
    while true; do
        # A separate process, because "set -e" is ignored to the left of "||".
        newer_than "$interval_minutes" || sh "$0" once ||
            echo "Backup failed; trying again in 5 minutes" >&2
        sleep 300 &
        wait $!
    done
    ;;
healthy)
    # Allow two extra hours for retries before reporting a problem.
    newer_than $((interval_minutes + 120))
    ;;
*)
    echo "Usage: backup.sh once|loop|healthy" >&2
    exit 2
    ;;
esac
