#!/usr/bin/env bash
#
# Säkerhetskopierar databasen och alla uppladdade underlag.
#
#   deploy/backup.sh [mapp]
#
# BACKUP_REMOTE (valfri) skickar också kopian bort från servern med rsync,
# till exempel: BACKUP_REMOTE=u12345@u12345.your-storagebox.de:nexvio
# KEEP_DAYS styr hur länge lokala kopior sparas (standard 30). Kopior på den
# andra platsen rensas inte, eftersom underlag ska finnas kvar i 7 år.

set -euo pipefail

cd "$(dirname "$0")/.."

BACKUP_DIR="${1:-backups}"
KEEP_DAYS="${KEEP_DAYS:-30}"
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file .env.production)
STAMP="$(date +%Y-%m-%d_%H%M%S)"

mkdir -p "$BACKUP_DIR"

"${COMPOSE[@]}" exec -T postgres pg_dump -U nexvio -d nexvio --format=custom > "$BACKUP_DIR/db_$STAMP.dump.tmp"
mv "$BACKUP_DIR/db_$STAMP.dump.tmp" "$BACKUP_DIR/db_$STAMP.dump"

"${COMPOSE[@]}" exec -T backend tar -czf - -C /app uploads > "$BACKUP_DIR/uploads_$STAMP.tar.gz.tmp"
mv "$BACKUP_DIR/uploads_$STAMP.tar.gz.tmp" "$BACKUP_DIR/uploads_$STAMP.tar.gz"

# En tom eller trasig kopia ska märkas direkt, inte när den behövs
[ -s "$BACKUP_DIR/db_$STAMP.dump" ] || { echo "Databaskopian är tom" >&2; exit 1; }
tar -tzf "$BACKUP_DIR/uploads_$STAMP.tar.gz" > /dev/null

if [ -n "${BACKUP_REMOTE:-}" ]; then
  rsync -a -e "ssh -p ${BACKUP_REMOTE_PORT:-23}" \
    "$BACKUP_DIR/db_$STAMP.dump" "$BACKUP_DIR/uploads_$STAMP.tar.gz" "$BACKUP_REMOTE/"
fi

find "$BACKUP_DIR" -maxdepth 1 -type f \( -name 'db_*.dump' -o -name 'uploads_*.tar.gz' \) -mtime "+$KEEP_DAYS" -delete

echo "Säkerhetskopia klar: $BACKUP_DIR/db_$STAMP.dump och uploads_$STAMP.tar.gz"
