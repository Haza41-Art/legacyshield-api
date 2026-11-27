#!/usr/bin/env bash
# Restaura un respaldo de la base de datos. ATENCIÓN: reemplaza los datos actuales.
# Uso: scripts/restore.sh backups/legacyshield_AAAAMMDD_HHMMSS.sql.gz
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && { set -a; . ./.env; set +a; }
ARCH="${1:?Uso: scripts/restore.sh <archivo .sql.gz>}"
[ -f "$ARCH" ] || { echo "No existe $ARCH"; exit 1; }
if [ "${FORCE:-0}" != "1" ]; then
  read -r -p "Esto reemplaza los datos de '$DB_NAME'. Escribe SI para continuar: " R
  [ "$R" = "SI" ] || { echo "Cancelado"; exit 1; }
fi
gunzip -c "$ARCH" | MYSQL_PWD="$DB_PASSWORD" mysql -h"${DB_HOST:-127.0.0.1}" -P"${DB_PORT:-3306}" -u"$DB_USER" "$DB_NAME"
echo "Restauración completa desde $ARCH"
