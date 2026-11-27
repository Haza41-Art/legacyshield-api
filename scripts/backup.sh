#!/usr/bin/env bash
# Respaldo de la base de datos y del archivo de configuración (.env).
# Uso: scripts/backup.sh        (imprime la ruta del respaldo creado)
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && { set -a; . ./.env; set +a; }
: "${DB_NAME:?Falta DB_NAME}" "${DB_USER:?Falta DB_USER}" "${DB_PASSWORD:?Falta DB_PASSWORD}"
DIR="${BACKUP_DIR:-backups}"
KEEP="${BACKUP_RETENTION:-7}"
mkdir -p "$DIR" && chmod 700 "$DIR"
SELLO="$(date +%Y%m%d_%H%M%S)"
ARCH="$DIR/${DB_NAME}_${SELLO}.sql.gz"
MYSQL_PWD="$DB_PASSWORD" mysqldump -h"${DB_HOST:-127.0.0.1}" -P"${DB_PORT:-3306}" -u"$DB_USER" \
  --single-transaction --routines --triggers "$DB_NAME" | gzip > "$ARCH"
chmod 600 "$ARCH"
# La configuración contiene secretos: queda con permisos 600 y debe copiarse fuera del servidor.
if [ -f .env ]; then cp .env "$DIR/env_${SELLO}.bak"; chmod 600 "$DIR/env_${SELLO}.bak"; fi
# Retención: se conservan solo los últimos $KEEP respaldos.
ls -1t "$DIR"/"${DB_NAME}"_*.sql.gz 2>/dev/null | tail -n +"$((KEEP + 1))" | xargs -r rm -f || true
ls -1t "$DIR"/env_*.bak 2>/dev/null | tail -n +"$((KEEP + 1))" | xargs -r rm -f || true
echo "$ARCH"
