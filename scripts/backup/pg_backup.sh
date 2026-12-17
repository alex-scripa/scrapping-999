#!/bin/sh
# Daily PostgreSQL backups with rotation: 7 daily and 4 weekly dumps per database by default.
#   pg_backup.sh          one backup now (for cron or a manual run)
#   pg_backup.sh --loop   stay running and back up once a day after BACKUP_HOUR (UTC), as the compose service does
# Connection comes from the usual PG* variables. Weekly copies are hard links, so they take no extra space
# until the daily copy they share is rotated out.
set -eu

BACKUP_DIR=${BACKUP_DIR:-/backups}
DATABASES=${BACKUP_DATABASES:-${PGDATABASE:-scrapping999}}
KEEP_DAILY=${BACKUP_KEEP_DAILY:-7}
KEEP_WEEKLY=${BACKUP_KEEP_WEEKLY:-4}
BACKUP_HOUR=${BACKUP_HOUR:-1}

log() { echo "$(date -u '+%Y-%m-%d %H:%M:%S') $*"; }

# Optional operator message, the same channels as the backend uses; silent when nothing is configured.
notify() {
  if [ -n "${NOTIFY_TELEGRAM_TOKEN:-}" ] && [ -n "${NOTIFY_TELEGRAM_CHAT:-}" ]; then
    wget -q -O /dev/null --post-data "chat_id=${NOTIFY_TELEGRAM_CHAT}&text=$1" \
      "https://api.telegram.org/bot${NOTIFY_TELEGRAM_TOKEN}/sendMessage" 2>/dev/null || log "telegram notification failed"
  fi
  if [ -n "${NOTIFY_WEBHOOK_URL:-}" ]; then
    text=$(printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g')
    wget -q -O /dev/null --header 'Content-Type: application/json' --post-data "{\"kind\":\"BACKUP\",\"text\":\"$text\"}" \
      "$NOTIFY_WEBHOOK_URL" 2>/dev/null || log "webhook notification failed"
  fi
}

prune() { # keep the newest N *.dump files of a folder
  ls -1t "$1"/*.dump 2>/dev/null | tail -n "+$(($2 + 1))" | while read -r old; do rm -f "$old"; log "removed $old"; done
}

backup_db() {
  db=$1
  dir="$BACKUP_DIR/$db"
  mkdir -p "$dir/daily" "$dir/weekly"
  latest=$(ls -1t "$dir"/daily/*.dump 2>/dev/null | head -1 || true)
  if [ -n "$latest" ]; then # refuse to fill the disk: need room for about two dumps of the last size
    need=$(( $(du -k "$latest" | cut -f1) * 2 ))
    free=$(df -Pk "$dir" | awk 'NR==2 {print $4}')
    if [ "$free" -lt "$need" ]; then
      log "ERROR $db: only ${free} KB free, need ${need} KB"; notify "Бэкап $db пропущен: на диске мало места (${free} КБ)"; return 1
    fi
  fi
  stamp=$(date -u +%Y%m%d-%H%M%S)
  final="$dir/daily/$db-$stamp.dump"
  partial="$dir/daily/.$db-$stamp.partial"
  log "dumping $db"
  if ! pg_dump -Fc -Z 6 -d "$db" -f "$partial"; then
    rm -f "$partial"; log "ERROR pg_dump $db failed"; notify "Бэкап $db не удался: ошибка pg_dump"; return 1
  fi
  # A readable table of contents shows the archive is complete.
  if ! pg_restore --list "$partial" > /dev/null; then
    rm -f "$partial"; log "ERROR $db archive unreadable"; notify "Бэкап $db не удался: архив не читается"; return 1
  fi
  mv "$partial" "$final"
  if [ "$(date -u +%u)" = 7 ] || [ -z "$(ls -A "$dir/weekly")" ]; then ln -f "$final" "$dir/weekly/"; fi
  prune "$dir/daily" "$KEEP_DAILY"
  prune "$dir/weekly" "$KEEP_WEEKLY"
  date -u +%Y-%m-%d > "$dir/.last-success"
  log "done $final ($(du -h "$final" | cut -f1))"
}

backup_all() {
  status=0
  for db in $DATABASES; do backup_db "$db" || status=1; done
  return $status
}

if [ "${1:-}" != "--loop" ]; then backup_all; exit $?; fi

log "backup loop: databases [$DATABASES], daily after ${BACKUP_HOUR}:00 UTC, keep $KEEP_DAILY daily + $KEEP_WEEKLY weekly"
while true; do
  today=$(date -u +%Y-%m-%d)
  hour=$(date -u +%H | sed 's/^0//')
  for db in $DATABASES; do
    # One attempt a day per database; a failure is retried the next day, not in a tight loop.
    if [ "$hour" -ge "$BACKUP_HOUR" ] && [ "$(cat "$BACKUP_DIR/$db/.last-attempt" 2>/dev/null || true)" != "$today" ]; then
      mkdir -p "$BACKUP_DIR/$db" && echo "$today" > "$BACKUP_DIR/$db/.last-attempt"
      backup_db "$db" || true
    fi
  done
  sleep 600
done
