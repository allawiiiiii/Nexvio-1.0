#!/usr/bin/env bash
#
# Återställer en säkerhetskopia. ERSÄTTER all nuvarande data.
#
#   deploy/restore.sh backups/db_XXX.dump backups/uploads_XXX.tar.gz

set -euo pipefail

cd "$(dirname "$0")/.."

DB_DUMP="${1:?Ange databaskopian}"
UPLOADS="${2:?Ange kopian av filerna}"
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file .env.production)

[ -s "$DB_DUMP" ] || { echo "Hittar inte $DB_DUMP" >&2; exit 1; }
tar -tzf "$UPLOADS" > /dev/null

if [ "${CONFIRM:-}" != "ja" ]; then
  read -r -p "All nuvarande data ersätts. Skriv ja för att fortsätta: " answer
  [ "$answer" = "ja" ] || { echo "Avbrutet."; exit 1; }
fi

"${COMPOSE[@]}" stop backend

"${COMPOSE[@]}" exec -T postgres pg_restore -U nexvio -d nexvio --clean --if-exists --no-owner < "$DB_DUMP"

"${COMPOSE[@]}" run --rm --no-deps -T --entrypoint sh backend -c "rm -rf /app/uploads/* && tar -xzf - -C /app" < "$UPLOADS"

"${COMPOSE[@]}" start backend

echo "Återställt från $DB_DUMP och $UPLOADS"
