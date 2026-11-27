-- LegacyShield API - Datos iniciales de catálogo (roles, permisos, sistema legado y endpoints).
-- Usa INSERT IGNORE: se puede ejecutar varias veces sin duplicar datos.
-- Uso: mysql -u USUARIO -p NOMBRE_BD < db/seed.sql

INSERT IGNORE INTO roles (nombre, descripcion) VALUES
 ('administrador', 'Administra clientes y consulta la bitácora de auditoría'),
 ('cliente_lectura', 'Aplicación cliente que solo puede consultar datos'),
 ('cliente_escritura', 'Aplicación cliente que puede consultar, insertar y actualizar datos');

INSERT IGNORE INTO permisos (nombre, descripcion) VALUES
 ('autenticar', 'Solicitar un token de acceso a la API'),
 ('leer_registros', 'Consultar registros del sistema legado'),
 ('escribir_registros', 'Insertar y actualizar registros del sistema legado'),
 ('consultar_auditoria', 'Consultar la bitácora de auditoría'),
 ('administrar_clientes', 'Registrar, modificar y revocar clientes'),
 ('ver_documentacion', 'Consultar la documentación OpenAPI/Swagger');

INSERT IGNORE INTO rol_permiso (id_rol, id_permiso)
SELECT r.id_rol, p.id_permiso FROM roles r JOIN permisos p
WHERE (r.nombre='administrador')
   OR (r.nombre='cliente_lectura'   AND p.nombre IN ('autenticar','leer_registros','ver_documentacion'))
   OR (r.nombre='cliente_escritura' AND p.nombre IN ('autenticar','leer_registros','escribir_registros','ver_documentacion'));

INSERT IGNORE INTO sistemas_legados (nombre, descripcion, tipo_conexion) VALUES
 ('Sistema legado principal', 'Base de datos heredada que expone la pasarela LegacyShield', 'base_datos');

INSERT IGNORE INTO endpoints (ruta, metodo_http, descripcion, id_sistema, id_permiso)
SELECT e.ruta, e.metodo, e.descr, e.sis, p.id_permiso FROM (
  SELECT '/api/auth/token' ruta, 'POST' metodo, 'Obtener token JWT (CU-01)' descr, NULL sis, 'autenticar' perm
  UNION ALL SELECT '/api/registros', 'GET', 'Consultar registros (CU-02)', (SELECT id_sistema FROM sistemas_legados WHERE nombre='Sistema legado principal'), 'leer_registros'
  UNION ALL SELECT '/api/registros', 'POST', 'Insertar un registro (CU-03)', (SELECT id_sistema FROM sistemas_legados WHERE nombre='Sistema legado principal'), 'escribir_registros'
  UNION ALL SELECT '/api/registros/{id}', 'PUT', 'Actualizar un registro (CU-04)', (SELECT id_sistema FROM sistemas_legados WHERE nombre='Sistema legado principal'), 'escribir_registros'
  UNION ALL SELECT '/api/auditoria', 'GET', 'Consultar bitácora (CU-06)', NULL, 'consultar_auditoria'
  UNION ALL SELECT '/api/clientes', 'POST', 'Registrar un cliente (CU-07)', NULL, 'administrar_clientes'
  UNION ALL SELECT '/api/clientes/{id}', 'PATCH', 'Modificar o revocar un cliente (CU-07)', NULL, 'administrar_clientes'
  UNION ALL SELECT '/api/docs', 'GET', 'Documentación OpenAPI (CU-08)', NULL, 'ver_documentacion'
) e JOIN permisos p ON p.nombre = e.perm;
