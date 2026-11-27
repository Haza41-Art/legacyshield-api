-- LegacyShield API - Estructura de la base de datos (segura para ejecutar varias veces).
-- NO borra datos: usa CREATE TABLE IF NOT EXISTS.
-- Uso: crear antes la base (CREATE DATABASE legacyshield CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;)
--      y ejecutar: mysql -u USUARIO -p NOMBRE_BD < db/schema.sql

-- ---------------------------------------------------------------------
-- 1. roles: perfiles de acceso (RF-01)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS roles (
  id_rol       INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  nombre       VARCHAR(40)   NOT NULL,
  descripcion  VARCHAR(200)  NOT NULL,
  CONSTRAINT pk_roles PRIMARY KEY (id_rol),
  CONSTRAINT uq_roles_nombre UNIQUE (nombre)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 2. permisos: acciones que se pueden autorizar (RF-01, RF-03)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS permisos (
  id_permiso   INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  nombre       VARCHAR(50)   NOT NULL,
  descripcion  VARCHAR(200)  NOT NULL,
  CONSTRAINT pk_permisos PRIMARY KEY (id_permiso),
  CONSTRAINT uq_permisos_nombre UNIQUE (nombre)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 3. rol_permiso: relación muchos a muchos entre roles y permisos
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rol_permiso (
  id_rol      INT UNSIGNED NOT NULL,
  id_permiso  INT UNSIGNED NOT NULL,
  CONSTRAINT pk_rol_permiso PRIMARY KEY (id_rol, id_permiso),
  CONSTRAINT fk_rolperm_rol FOREIGN KEY (id_rol)
    REFERENCES roles (id_rol) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_rolperm_permiso FOREIGN KEY (id_permiso)
    REFERENCES permisos (id_permiso) ON UPDATE CASCADE ON DELETE CASCADE,
  INDEX idx_rolperm_permiso (id_permiso)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 4. clientes: aplicaciones y administradores autorizados (CU-01, CU-07)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS clientes (
  id_cliente      INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  identificador   VARCHAR(60)   NOT NULL,
  nombre          VARCHAR(100)  NOT NULL,
  correo_contacto VARCHAR(120)  NULL,
  secreto_hash    VARCHAR(255)  NOT NULL,
  estado          ENUM('activo','deshabilitado','revocado') NOT NULL DEFAULT 'activo',
  intentos_fallidos TINYINT UNSIGNED NOT NULL DEFAULT 0,
  bloqueado_hasta DATETIME      NULL,
  fecha_registro  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  id_rol          INT UNSIGNED  NOT NULL,
  CONSTRAINT pk_clientes PRIMARY KEY (id_cliente),
  CONSTRAINT uq_clientes_identificador UNIQUE (identificador),
  CONSTRAINT fk_clientes_rol FOREIGN KEY (id_rol)
    REFERENCES roles (id_rol) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT ck_clientes_intentos CHECK (intentos_fallidos <= 20),
  INDEX idx_clientes_rol (id_rol),
  INDEX idx_clientes_estado (estado)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 5. tokens: tokens JWT emitidos, para controlar vigencia y revocación
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tokens (
  id_token          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  jti               CHAR(36)        NOT NULL,
  fecha_emision     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  fecha_expiracion  DATETIME        NOT NULL,
  revocado          TINYINT(1)      NOT NULL DEFAULT 0,
  id_cliente        INT UNSIGNED    NOT NULL,
  CONSTRAINT pk_tokens PRIMARY KEY (id_token),
  CONSTRAINT uq_tokens_jti UNIQUE (jti),
  CONSTRAINT fk_tokens_cliente FOREIGN KEY (id_cliente)
    REFERENCES clientes (id_cliente) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT ck_tokens_vigencia CHECK (fecha_expiracion > fecha_emision),
  CONSTRAINT ck_tokens_revocado CHECK (revocado IN (0,1)),
  INDEX idx_tokens_cliente (id_cliente),
  INDEX idx_tokens_expiracion (fecha_expiracion)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 6. sistemas_legados: sistemas heredados conectados a la pasarela
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sistemas_legados (
  id_sistema    INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  nombre        VARCHAR(100)  NOT NULL,
  descripcion   VARCHAR(250)  NULL,
  tipo_conexion ENUM('base_datos','archivo','servicio') NOT NULL DEFAULT 'base_datos',
  activo        TINYINT(1)    NOT NULL DEFAULT 1,
  CONSTRAINT pk_sistemas_legados PRIMARY KEY (id_sistema),
  CONSTRAINT uq_sistemas_nombre UNIQUE (nombre),
  CONSTRAINT ck_sistemas_activo CHECK (activo IN (0,1))
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 7. endpoints: rutas de la API y el permiso que exige cada una
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS endpoints (
  id_endpoint   INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  ruta          VARCHAR(150)  NOT NULL,
  metodo_http   ENUM('GET','POST','PUT','PATCH','DELETE') NOT NULL,
  descripcion   VARCHAR(250)  NOT NULL,
  activo        TINYINT(1)    NOT NULL DEFAULT 1,
  id_sistema    INT UNSIGNED  NULL,
  id_permiso    INT UNSIGNED  NOT NULL,
  CONSTRAINT pk_endpoints PRIMARY KEY (id_endpoint),
  CONSTRAINT uq_endpoints_ruta_metodo UNIQUE (ruta, metodo_http),
  CONSTRAINT fk_endpoints_sistema FOREIGN KEY (id_sistema)
    REFERENCES sistemas_legados (id_sistema) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_endpoints_permiso FOREIGN KEY (id_permiso)
    REFERENCES permisos (id_permiso) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT ck_endpoints_activo CHECK (activo IN (0,1)),
  INDEX idx_endpoints_sistema (id_sistema),
  INDEX idx_endpoints_permiso (id_permiso)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 8. mapeo_campos: traducción de campos legados a JSON (RF-02)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mapeo_campos (
  id_mapeo        INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  entidad_legada  VARCHAR(80)   NOT NULL,
  campo_legado    VARCHAR(80)   NOT NULL,
  campo_json      VARCHAR(80)   NOT NULL,
  tipo_json       ENUM('string','number','boolean','date') NOT NULL DEFAULT 'string',
  id_sistema      INT UNSIGNED  NOT NULL,
  CONSTRAINT pk_mapeo_campos PRIMARY KEY (id_mapeo),
  CONSTRAINT uq_mapeo_campo UNIQUE (id_sistema, entidad_legada, campo_legado),
  CONSTRAINT fk_mapeo_sistema FOREIGN KEY (id_sistema)
    REFERENCES sistemas_legados (id_sistema) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 9. solicitudes_auditoria: bitácora de cada petición a la API (RF-04)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS solicitudes_auditoria (
  id_solicitud     BIGINT UNSIGNED   NOT NULL AUTO_INCREMENT,
  fecha_hora       DATETIME(3)       NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  metodo_http      VARCHAR(10)       NOT NULL,
  ruta             VARCHAR(200)      NOT NULL,
  codigo_http      SMALLINT UNSIGNED NOT NULL,
  ip_origen        VARCHAR(45)       NULL,
  tiempo_respuesta_ms INT UNSIGNED   NULL,
  detalle          VARCHAR(250)      NULL,
  id_cliente       INT UNSIGNED      NULL,
  id_endpoint      INT UNSIGNED      NULL,
  CONSTRAINT pk_solicitudes PRIMARY KEY (id_solicitud),
  CONSTRAINT fk_solic_cliente FOREIGN KEY (id_cliente)
    REFERENCES clientes (id_cliente) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_solic_endpoint FOREIGN KEY (id_endpoint)
    REFERENCES endpoints (id_endpoint) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT ck_solic_codigo CHECK (codigo_http BETWEEN 100 AND 599),
  INDEX idx_solic_fecha (fecha_hora),
  INDEX idx_solic_cliente_fecha (id_cliente, fecha_hora),
  INDEX idx_solic_endpoint (id_endpoint),
  INDEX idx_solic_codigo (codigo_http)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 10. alertas_seguridad: anomalías detectadas en la bitácora (RF-04)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alertas_seguridad (
  id_alerta        INT UNSIGNED    NOT NULL AUTO_INCREMENT,
  fecha_hora       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  tipo             ENUM('intentos_fallidos','acceso_denegado','falla_bitacora','otro') NOT NULL,
  descripcion      VARCHAR(250)    NOT NULL,
  atendida         TINYINT(1)      NOT NULL DEFAULT 0,
  id_solicitud     BIGINT UNSIGNED NULL,
  id_cliente       INT UNSIGNED    NULL,
  id_cliente_atendio INT UNSIGNED  NULL,
  CONSTRAINT pk_alertas PRIMARY KEY (id_alerta),
  CONSTRAINT fk_alertas_solicitud FOREIGN KEY (id_solicitud)
    REFERENCES solicitudes_auditoria (id_solicitud) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_alertas_cliente FOREIGN KEY (id_cliente)
    REFERENCES clientes (id_cliente) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_alertas_atendio FOREIGN KEY (id_cliente_atendio)
    REFERENCES clientes (id_cliente) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT ck_alertas_atendida CHECK (atendida IN (0,1)),
  INDEX idx_alertas_solicitud (id_solicitud),
  INDEX idx_alertas_cliente (id_cliente),
  INDEX idx_alertas_atendio (id_cliente_atendio),
  INDEX idx_alertas_pendientes (atendida, fecha_hora)
) ENGINE=InnoDB;
