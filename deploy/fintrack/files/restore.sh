#!/bin/sh
# Restores a backup made by backup.sh.
#
#   restore.sh --check <file>   prove the backup restores; changes nothing
#   restore.sh <file>           replace the live database; stop the app first
#
# The backup is loaded into a new database, which then swaps names with the live
# one. If loading fails, the live database is untouched. The replaced database
# is kept until you drop it.
set -eu

check=false
if [ "${1:-}" = "--check" ]; then
    check=true
    shift
fi
if [ $# -ne 1 ]; then
    echo "Usage: restore.sh [--check] <file>" >&2
    exit 2
fi
case "$1" in
*/*) file="$1" ;;
*) file="${BACKUP_DIR:-/backups}/$1" ;;
esac
if [ ! -r "$file" ]; then
    echo "Cannot read $file" >&2
    exit 1
fi

export PGHOST="${POSTGRES_HOST:-db}"
export PGPORT="${POSTGRES_PORT:-5432}"
export PGUSER="$POSTGRES_USER"
export PGPASSWORD="$POSTGRES_PASSWORD"
export PGDATABASE=postgres

stamp="$(date -u +%Y%m%d%H%M%S)"
live="$POSTGRES_DB"
new="fintrack_restore_$stamp"
old="fintrack_replaced_$stamp"

sql() {
    psql --no-psqlrc --quiet --tuples-only --no-align --set=ON_ERROR_STOP=1 \
        --set=live="$live" --set=new="$new" --set=old="$old" "$@"
}

if [ "$check" = false ]; then
    connections="$(echo "SELECT count(*) FROM pg_stat_activity WHERE datname = :'live';" | sql)"
    if [ "$connections" != 0 ]; then
        echo "$live has $connections open connection(s). Stop the app first." >&2
        exit 1
    fi
fi

# After a successful swap this name no longer exists, so nothing is dropped.
trap 'dropdb --if-exists "$new" 2>/dev/null' EXIT
createdb --template=template0 "$new"
pg_restore --exit-on-error --single-transaction --no-owner --no-privileges \
    --dbname="$new" "$file"

if [ "$check" = true ]; then
    echo "OK: $file restores cleanly. The live database was not changed."
    exit 0
fi

sql --single-transaction <<'SQL'
ALTER DATABASE :"live" RENAME TO :"old";
ALTER DATABASE :"new" RENAME TO :"live";
SQL

echo "Restored $file into $live."
echo "The previous database was kept as $old."
