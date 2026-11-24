# Prompt usado con la IA (Claude) – Actividad 06

## Contexto del proyecto
LegacyShield API es una pasarela REST que protege y expone sistemas legados a aplicaciones web y móviles.
Tecnologías: Python 3, Flask, PyMySQL, PyJWT, MySQL 8 (InnoDB). Las respuestas son JSON.

## Requerimiento y caso de uso
- RF-01: el sistema debe validar las credenciales del cliente mediante tokens (JWT) antes de permitir el uso de la API.
- CU-01 «Autenticarse en la API». Flujo normal: el cliente envía identificador y secreto; la API valida el formato; verifica las
  credenciales contra los clientes autorizados; genera un JWT con vigencia limitada y los permisos del cliente; responde 200 con el token;
  registra el intento en la bitácora (CU-05).
  Alternativos/excepciones: formato incorrecto -> 400; credenciales incorrectas -> 401 y se registra el intento fallido;
  cliente deshabilitado o revocado -> 403; intentos fallidos consecutivos -> bloqueo temporal.
- Pantalla del prototipo: P01 «Inicio de sesión» (campos Identificador y Secreto, botón Iniciar sesión, errores 400 y 401).

## Base de datos (ya creada, no modificar el esquema)
- clientes(id_cliente PK, identificador UNIQUE, nombre, secreto_hash VARCHAR(255), estado ENUM('activo','deshabilitado','revocado'),
  intentos_fallidos TINYINT, bloqueado_hasta DATETIME NULL, id_rol FK)
- roles(id_rol, nombre), permisos(id_permiso, nombre), rol_permiso(id_rol, id_permiso)
- tokens(id_token, jti CHAR(36) UNIQUE, fecha_emision, fecha_expiracion, revocado, id_cliente FK)
- endpoints(id_endpoint, ruta, metodo_http, ...) y solicitudes_auditoria(id_solicitud, fecha_hora, metodo_http, ruta, codigo_http,
  ip_origen, tiempo_respuesta_ms, detalle, id_cliente NULL, id_endpoint NULL)

## Reglas de negocio
- El secreto nunca se guarda en texto plano: se compara contra secreto_hash.
- Vigencia del token configurable (por defecto 60 min). El JWT lleva sub (id del cliente), jti, iat, exp, rol y permisos.
- Cada intento (exitoso o no) debe quedar en solicitudes_auditoria.
- Mensajes de error que no revelen si el identificador existe.
- Ninguna contraseña, clave o secreto va dentro del código: todo se lee de variables de entorno.

## Petición
Implementa el endpoint POST /api/auth/token del CU-01 con Flask. Usa consultas parametrizadas. Separa la configuración y la conexión a la base
de datos en módulos aparte. No agregues librerías además de Flask, PyMySQL y PyJWT. Devuelve {"access_token", "token_type":"Bearer", "expires_in"}.
Incluye comentarios breves en español.
