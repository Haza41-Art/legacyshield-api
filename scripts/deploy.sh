#!/usr/bin/env bash
# Despliega una versión (etiqueta de Git) con respaldo previo, verificación de salud y rollback automático.
# Uso: scripts/deploy.sh v0.3.0
# Nota: la versión de VERSION debe coincidir con la que reporta /health; así se evita dar por bueno un proceso viejo.
# Variables opcionales: VENV (por defecto .venv), RESTART_CMD (por defecto "sudo systemctl restart legacyshield"),
#                       HEALTH_URL (por defecto http://127.0.0.1:$PORT/health)
set -uo pipefail
cd "$(dirname "$0")/.."
NUEVA="${1:?Uso: scripts/deploy.sh <etiqueta, por ejemplo v0.3.0>}"
[ -f .env ] && { set -a; . ./.env; set +a; }
VENV="${VENV:-.venv}"
RESTART_CMD="${RESTART_CMD:-sudo systemctl restart legacyshield}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:${PORT:-8000}/health}"
ANTERIOR="$(git describe --tags --exact-match 2>/dev/null || git rev-parse HEAD)"
log() { echo "[deploy $(date +%H:%M:%S)] $*"; }

aplicar() {   # instala la versión $1 y reinicia el servicio
  git checkout -q "$1" || return 1
  "$VENV/bin/pip" install -q -r requirements.txt || return 1
  if [ -f db/schema.sql ]; then
    MYSQL_PWD="$DB_PASSWORD" mysql -h"${DB_HOST:-127.0.0.1}" -P"${DB_PORT:-3306}" -u"$DB_USER" "$DB_NAME" < db/schema.sql || return 1
  fi
  eval "$RESTART_CMD" || return 1
}
saludable() { # espera hasta 15 s a que /health responda "ok" CON LA VERSIÓN que se acaba de instalar
  local esperada
  esperada="$(tr -d '[:space:]' < VERSION)"
  for _ in $(seq 1 15); do
    RESP="$(curl -fsS "$HEALTH_URL" 2>/dev/null)" && echo "$RESP" | grep -q '"estado":"ok"' \
      && echo "$RESP" | grep -q "\"version\":\"$esperada\"" && return 0
    sleep 1
  done
  return 1
}

log "Versión actual: $ANTERIOR  ->  nueva: $NUEVA"
log "1/4 Respaldo previo"
ARCH="$(scripts/backup.sh)" || { log "No se pudo respaldar; se cancela el despliegue"; exit 1; }
log "Respaldo creado: $ARCH"
git fetch -q --tags 2>/dev/null || true
log "2/4 Instalando $NUEVA"
if aplicar "$NUEVA" && saludable; then
  log "3/4 Verificación de salud correcta"
  log "4/4 Despliegue de $NUEVA terminado: $(curl -fsS "$HEALTH_URL")"
  exit 0
fi
log "FALLÓ el despliegue de $NUEVA -> ROLLBACK a $ANTERIOR"
aplicar "$ANTERIOR"
if saludable; then
  log "Rollback correcto: el sistema volvió a $ANTERIOR (respaldo disponible en $ARCH)"
else
  log "ROLLBACK FALLÓ: se requiere intervención manual. Para restaurar datos: scripts/restore.sh $ARCH"
fi
exit 1
