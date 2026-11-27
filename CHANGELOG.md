# Notas de versión

## v0.3.0 — 2026-11-27 (versión preparada para despliegue)
**Incluye**
- Inicio de sesión con JWT, bloqueo temporal tras 5 intentos fallidos (CU-01, RF-01).
- Consulta de la bitácora de auditoría con filtros y paginación (CU-06, RF-04).
- Registro y revocación de clientes (CU-07, RF-01).
- Verificación de salud `GET /health`.

**Nuevo en esta versión**
- Despliegue: gunicorn (`wsgi.py`, `gunicorn.conf.py`), `Dockerfile`, `scripts/deploy.sh` con verificación de salud y rollback automático.
- Respaldo y restauración: `scripts/backup.sh` y `scripts/restore.sh`.
- Base de datos: `db/schema.sql` y `db/seed.sql`, seguros para ejecutarse varias veces.
- Configuración: más variables de entorno y validación de la clave JWT en producción.
- CI: flujo de GitHub Actions con linter y pruebas; flujo de liberación por etiqueta.
- Dependencias separadas (`requirements.txt` y `requirements-dev.txt`).

**Correcciones**
- `scripts/backup.sh` terminaba con error si no existía el archivo `.env`.
- `scripts/deploy.sh` daba por bueno un despliegue si seguía respondiendo el proceso anterior; ahora exige que `/health` reporte la versión instalada y, si no, hace rollback.
- Estilo de código: problemas encontrados por flake8 en `app/rutas.py` y en las pruebas.

**Limitaciones conocidas**
- RF-02 y RF-03 (datos del sistema legado) y la documentación OpenAPI no están implementados.
- HTTPS no está en la aplicación: requiere un proxy inverso con TLS.

## v0.2.0 — Actividades 06 y 07
- Verificación de token y permisos, bitácora (CU-06) y administración de clientes (CU-07).
- Plan de pruebas de 21 casos. Correcciones: BUG-01 (mayúsculas en el identificador) y BUG-02 (validación de `id_cliente`).

## v0.1.0 — Actividad 06
- Autenticación con JWT (CU-01 / RF-01) e intentos fallidos con bloqueo.
