#!/bin/sh
# Proves the newest backup can be restored: loads it into a temporary database, checks the schema version and
# the main tables, then drops the temporary database. The source database is not touched.
#   restore_check.sh [database] [dump file]
set -eu

BACKUP_DIR=${BACKUP_DIR:-/backups}
db=${1:-${BACKUP_DATABASES:-${PGDATABASE:-scrapping999}}}
db=${db%% *}
dump=${2:-$(ls -1t "$BACKUP_DIR/$db"/daily/*.dump 2>/dev/null | head -1 || true)}
[ -n "$dump" ] && [ -f "$dump" ] || { echo "no dump found for $db in $BACKUP_DIR/$db/daily"; exit 1; }

check_db="restore_check_$(date -u +%Y%m%d%H%M%S)"
cleanup() { psql -q -d postgres -c "DROP DATABASE IF EXISTS \"$check_db\"" >/dev/null 2>&1 || true; }
trap cleanup EXIT

echo "restoring $dump into $check_db"
psql -q -d postgres -c "CREATE DATABASE \"$check_db\""
started=$(date +%s)
pg_restore -d "$check_db" --no-owner -j "${RESTORE_JOBS:-4}" --exit-on-error "$dump"
echo "restored in $(( $(date +%s) - started )) s"

version=$(psql -At -d "$check_db" -c "SELECT max(version::int) FROM flyway_schema_history WHERE success AND version ~ '^[0-9]+$'")
echo "schema version: V$version"
failed=0
for table in property_listing property_sale_listing property_rental_listing property_price_history scraping_job; do
  exists=$(psql -At -d "$check_db" -c "SELECT to_regclass('public.$table') IS NOT NULL")
  if [ "$exists" != "t" ]; then echo "MISSING table $table"; failed=1; continue; fi
  restored=$(psql -At -d "$check_db" -c "SELECT count(*) FROM $table")
  echo "$table: $restored rows"
done
listings=$(psql -At -d "$check_db" -c "SELECT count(*) FROM property_listing")
[ "$listings" -gt 0 ] || { echo "property_listing is empty"; failed=1; }
if [ "$failed" = 0 ]; then echo "RESTORE CHECK PASSED"; else echo "RESTORE CHECK FAILED"; fi
exit $failed
