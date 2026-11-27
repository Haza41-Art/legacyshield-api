"""Aplicación Flask de LegacyShield API."""
import logging
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from flask import Flask, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from . import auditoria
from .config import Config
from .db import get_connection

RUTA_TOKEN = "/api/auth/token"
VERSION = (Path(__file__).resolve().parent.parent / "VERSION").read_text().strip()
# Hash de relleno: se compara cuando el cliente no existe para que la respuesta
# tarde lo mismo y no se pueda adivinar qué identificadores existen.
HASH_RELLENO = generate_password_hash("relleno-para-igualar-tiempos")
log = logging.getLogger(__name__)


def _ahora():
    """Hora UTC sin zona horaria (así se guardan los DATETIME)."""
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _auditar(cur, codigo, id_cliente, inicio, detalle=None):
    auditoria.registrar(cur, "POST", RUTA_TOKEN, codigo, id_cliente, inicio, detalle)


def _formato_valido(datos):
    return (isinstance(datos, dict)
            and isinstance(datos.get("identificador"), str) and datos["identificador"].strip() != ""
            and isinstance(datos.get("secreto"), str) and datos["secreto"] != ""
            and len(datos["identificador"]) <= 60 and len(datos["secreto"]) <= 128)


def create_app():
    app = Flask(__name__)

    @app.get("/health")
    def salud():
        """Verificación de salud para el despliegue: comprueba que la base de datos responde."""
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
            conn.close()
            return jsonify(estado="ok", version=VERSION, ambiente=Config.APP_ENV), 200
        except Exception:
            log.exception("Falló la verificación de salud")
            return jsonify(estado="error"), 503

    @app.post(RUTA_TOKEN)
    def obtener_token():
        inicio = time.time()
        datos = request.get_json(silent=True)
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                # 1. Validar formato (A1 -> 400)
                if not _formato_valido(datos):
                    _auditar(cur, 400, None, inicio, "Formato incorrecto")
                    conn.commit()
                    return jsonify(error="Se requieren identificador y secreto"), 400

                identificador, secreto = datos["identificador"].strip(), datos["secreto"]
                cur.execute("SELECT c.*, r.nombre AS rol FROM clientes c JOIN roles r ON r.id_rol=c.id_rol"
                            " WHERE c.identificador=%s", (identificador,))
                cliente = cur.fetchone()
                # La base compara sin distinguir mayúsculas; el identificador sí debe coincidir exactamente.
                if cliente and cliente["identificador"] != identificador:
                    cliente = None
                ahora = _ahora()

                # 2. Cliente bloqueado temporalmente (E4 -> 429)
                if cliente and cliente["bloqueado_hasta"] and cliente["bloqueado_hasta"] > ahora:
                    _auditar(cur, 429, cliente["id_cliente"], inicio, "Cliente bloqueado temporalmente")
                    conn.commit()
                    espera = int((cliente["bloqueado_hasta"] - ahora).total_seconds())
                    respuesta = jsonify(error="Demasiados intentos fallidos. Intente más tarde")
                    respuesta.headers["Retry-After"] = str(espera)
                    return respuesta, 429

                # 3. Credenciales incorrectas (E1 -> 401); mismo mensaje exista o no el cliente
                hash_guardado = cliente["secreto_hash"] if cliente else HASH_RELLENO
                if not check_password_hash(hash_guardado, secreto) or cliente is None:
                    if cliente:
                        intentos = cliente["intentos_fallidos"] + 1
                        if intentos >= Config.MAX_INTENTOS:
                            cur.execute("UPDATE clientes SET intentos_fallidos=0, bloqueado_hasta=%s WHERE id_cliente=%s",
                                        (ahora + timedelta(minutes=Config.MINUTOS_BLOQUEO), cliente["id_cliente"]))
                        else:
                            cur.execute("UPDATE clientes SET intentos_fallidos=%s WHERE id_cliente=%s",
                                        (intentos, cliente["id_cliente"]))
                    _auditar(cur, 401, cliente["id_cliente"] if cliente else None, inicio, "Credenciales incorrectas")
                    conn.commit()
                    return jsonify(error="Credenciales incorrectas"), 401

                # 4. Cliente deshabilitado o revocado (E2 -> 403)
                if cliente["estado"] != "activo":
                    _auditar(cur, 403, cliente["id_cliente"], inicio, "Cliente " + cliente["estado"])
                    conn.commit()
                    return jsonify(error="Cliente deshabilitado o revocado"), 403

                # 5. Éxito: generar JWT con los permisos del rol y guardarlo
                cur.execute("SELECT p.nombre FROM rol_permiso rp JOIN permisos p ON p.id_permiso=rp.id_permiso"
                            " WHERE rp.id_rol=%s ORDER BY p.nombre", (cliente["id_rol"],))
                permisos = [f["nombre"] for f in cur.fetchall()]
                expira = ahora + timedelta(minutes=Config.TOKEN_MINUTES)
                jti = str(uuid.uuid4())
                token = jwt.encode({"sub": str(cliente["id_cliente"]), "jti": jti, "iat": ahora, "exp": expira,
                                    "rol": cliente["rol"], "permisos": permisos}, Config.JWT_SECRET, algorithm="HS256")
                cur.execute("INSERT INTO tokens (jti, fecha_emision, fecha_expiracion, id_cliente) VALUES (%s,%s,%s,%s)",
                            (jti, ahora, expira, cliente["id_cliente"]))
                cur.execute("UPDATE clientes SET intentos_fallidos=0, bloqueado_hasta=NULL WHERE id_cliente=%s",
                            (cliente["id_cliente"],))
                _auditar(cur, 200, cliente["id_cliente"], inicio)
                conn.commit()
            return jsonify(access_token=token, token_type="Bearer", expires_in=Config.TOKEN_MINUTES * 60), 200
        finally:
            conn.close()

    from .rutas import registrar_rutas
    registrar_rutas(app)
    return app
