# LegacyShield API

Pasarela REST segura para conectar sistemas legados con aplicaciones web y móviles. Proyecto de Ingeniería de Software, L.I. Informática, UAEM.

**Versión actual:** 0.3.0 (archivo `VERSION`) · Notas de la versión en [`CHANGELOG.md`](CHANGELOG.md)

## Funcionalidades incluidas
| Funcionalidad | Requisito / caso de uso | Endpoint |
|---|---|---|
| Inicio de sesión con JWT, bloqueo por intentos fallidos | RF-01 / CU-01 | `POST /api/auth/token` |
| Consulta de la bitácora de auditoría (filtros y paginación) | RF-04 / CU-06 | `GET /api/auditoria` |
| Registro y revocación de clientes | RF-01 / CU-07 | `POST /api/clientes`, `PATCH /api/clientes/<id>` |
| Verificación de salud (despliegue) | — | `GET /health` |

**Pendiente:** consulta e inserción/actualización de datos del sistema legado (RF-02, RF-03), documentación OpenAPI (RNF-04) y cifrado HTTPS en la aplicación (RNF-01; se resuelve con un proxy TLS, ver «Despliegue»).

## Ambientes
`DEV  →  QA  →  PROD`

| Ambiente | Propósito | Base de datos | `APP_ENV` |
|---|---|---|---|
| DEV | Desarrollo en la computadora de cada integrante | MySQL/MariaDB local (`legacyshield`) | `dev` |
| QA | Ejecutar pruebas automáticas y revisar la versión antes de liberarla (CI y servidor de pruebas) | Base nueva y desechable (`legacyshield_qa`) | `qa` |
| PROD | Operación real para los clientes | Servidor de base de datos propio, con respaldos | `prod` |

## Requisitos
- Python 3.10 o superior (probado con 3.12)
- MySQL 8.0+ o MariaDB 10.6+ (probado con MariaDB 10.11)
- `git`, `curl` y el cliente `mysql` / `mysqldump` (para scripts y respaldos)

## Configuración (variables de entorno)
Copia `.env.example` como `.env` y llena tus valores. **`.env` nunca se sube al repositorio.**

| Variable | Descripción | Obligatoria |
|---|---|---|
| `DB_USER`, `DB_PASSWORD` | Usuario y contraseña de la base de datos | Sí |
| `JWT_SECRET` | Clave para firmar los tokens (en `prod`, mínimo 32 caracteres) | Sí |
| `DB_HOST`, `DB_PORT`, `DB_NAME` | Servidor, puerto y nombre de la base (`localhost`, `3306`, `legacyshield`) | No |
| `APP_ENV` | `dev`, `qa` o `prod` | No (`dev`) |
| `TOKEN_MINUTES`, `MAX_INTENTOS`, `MINUTOS_BLOQUEO` | Vigencia del token y política de bloqueo (60, 5, 15) | No |
| `HOST`, `PORT`, `WEB_CONCURRENCY` | Servidor web gunicorn (`127.0.0.1`, `8000`, `2`) | No |
| `BACKUP_DIR`, `BACKUP_RETENTION` | Carpeta y cantidad de respaldos a conservar (`backups`, `7`) | No |

Para generar una clave segura: `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`

## Instalación paso a paso
```bash
# 1. Descargar el código de una versión estable
git clone <LIGA_DEL_REPOSITORIO> legacyshield && cd legacyshield
git checkout v0.3.0

# 2. Entorno virtual y dependencias
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt            # para desarrollo: requirements-dev.txt

# 3. Base de datos (como administrador de MySQL)
mysql -u root -p -e "CREATE DATABASE legacyshield CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  CREATE USER 'legacy_app'@'localhost' IDENTIFIED BY 'ESCRIBE_UNA_CONTRASEÑA';
  GRANT ALL ON legacyshield.* TO 'legacy_app'@'localhost';"
mysql -u legacy_app -p legacyshield < db/schema.sql     # tablas, llaves, índices
mysql -u legacy_app -p legacyshield < db/seed.sql       # roles, permisos y endpoints iniciales

# 4. Configuración
cp .env.example .env && chmod 600 .env     # editar con tus valores
set -a; . ./.env; set +a                    # cargar las variables en la terminal

# 5. Crear el primer administrador (pide el secreto por teclado)
python create_client.py admin-ti "Administrador TI" administrador

# 6. Iniciar
gunicorn -c gunicorn.conf.py wsgi:app       # servidor de producción
# (solo desarrollo:  flask --app app run)
```
Verificación: `curl http://127.0.0.1:8000/health` debe responder `{"estado":"ok", ...}`.
Prueba de inicio de sesión: `curl -X POST http://127.0.0.1:8000/api/auth/token -H "Content-Type: application/json" -d '{"identificador":"admin-ti","secreto":"TU_SECRETO"}'`

> `db/legacyshield_db.sql` es el script completo de la Actividad 04 e incluye `DROP DATABASE`: **no usarlo en QA ni PROD**. Para instalar y actualizar se usan `db/schema.sql` y `db/seed.sql`, que no borran datos y se pueden ejecutar varias veces.

## Pruebas y calidad
```bash
pip install -r requirements-dev.txt
flake8                                  # linter
pytest -v                               # pruebas automáticas (necesitan la base de datos y las variables)
python -m tests.plan_pruebas resultados.json   # plan de pruebas de la Actividad 07 (21 casos)
```

## Integración continua (CI/CD)
```
Desarrollador → git push → GitHub → [CI] instalar → flake8 → crear BD → pytest → plan de pruebas
   → (aprobado) → etiqueta vX.Y.Z → [Release] paquete → aprobación manual → scripts/deploy.sh en QA → PROD
```
- `.github/workflows/ci.yml`: en cada push a `main` y en cada pull request instala dependencias, ejecuta el linter, crea una base MySQL 8 temporal y corre todas las pruebas.
- `.github/workflows/release.yml`: al crear una etiqueta `v*` empaqueta el código y crea la liberación en GitHub.
- El despliegue es manual y controlado con `scripts/deploy.sh`.

## Despliegue
```bash
# En el servidor, dentro del repositorio ya instalado (pasos de instalación):
scripts/deploy.sh v0.3.0
```
El script hace: respaldo de la base → instala la versión (checkout, dependencias, `db/schema.sql`) → reinicia el servicio → verifica `/health`. **Si falla, hace rollback automático** a la versión anterior.
Variables: `RESTART_CMD` (por defecto `sudo systemctl restart legacyshield`), `HEALTH_URL`, `VENV`.

Ejemplo de servicio systemd (`/etc/systemd/system/legacyshield.service`, *no probado*):
```ini
[Unit]
Description=LegacyShield API
After=network.target mysql.service
[Service]
User=legacy
WorkingDirectory=/srv/legacyshield
EnvironmentFile=/srv/legacyshield/.env
ExecStart=/srv/legacyshield/.venv/bin/gunicorn -c gunicorn.conf.py wsgi:app
Restart=on-failure
[Install]
WantedBy=multi-user.target
```
**HTTPS (RNF-01):** gunicorn escucha en `127.0.0.1`; en producción debe ir detrás de un proxy inverso (por ejemplo nginx) con certificado TLS.
También se incluye un `Dockerfile` (*no probado*).

## Respaldo, recuperación y rollback
| Qué | Cómo | Frecuencia |
|---|---|---|
| Base de datos | `scripts/backup.sh` (mysqldump comprimido, permisos 600, conserva los últimos `BACKUP_RETENTION`) | Diario con cron y antes de cada despliegue |
| Configuración (`.env`) | `scripts/backup.sh` la copia con permisos 600; guardar una copia cifrada fuera del servidor | Con cada cambio |
| Archivos cargados por usuarios | El sistema no almacena archivos de usuarios | — |
| Código | El repositorio Git y sus etiquetas de versión | — |

- Restaurar datos: `scripts/restore.sh backups/legacyshield_AAAAMMDD_HHMMSS.sql.gz`
- **Si una versión nueva falla:** `deploy.sh` regresa solo a la versión anterior. Manual: `git checkout <versión anterior>`, `pip install -r requirements.txt`, reiniciar el servicio y comprobar `/health`; si hubo daño en los datos, `scripts/restore.sh` con el respaldo previo al despliegue.
- Regla para cambios de base de datos: deben ser **aditivos** (agregar tablas o columnas, no borrar ni renombrar), para que la versión anterior siga funcionando después de un rollback.

Ejemplo de cron para respaldo diario a las 2:00: `0 2 * * * cd /srv/legacyshield && scripts/backup.sh >> backups/cron.log 2>&1`

## Mantenimiento
| Tipo | Ejemplo en este proyecto |
|---|---|
| Correctivo | Corregir que el identificador no distinguía mayúsculas (BUG-01) |
| Adaptativo | Actualizar a una nueva versión de MySQL o de Python y ajustar las dependencias |
| Perfectivo | Agregar los endpoints de consulta y escritura sobre el sistema legado (RF-02, RF-03) o generar la documentación OpenAPI |
| Preventivo | Ejecutar el linter y las pruebas en cada push; revisar y actualizar dependencias con vulnerabilidades |

## Estructura del repositorio
```
app/            código de la API (config, db, rutas, seguridad, auditoría)
db/             schema.sql y seed.sql (instalación) y legacyshield_db.sql (Actividad 04, destructivo)
scripts/        backup.sh, restore.sh, deploy.sh
tests/          pruebas automáticas y plan de pruebas
docs/           prompt de IA y resultados de las pruebas
.github/        flujos de CI y de liberación
```
