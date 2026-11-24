"""Aplicación Flask de LegacyShield API."""
import time
import uuid
from datetime import datetime, timedelta

import jwt
from flask import Flask, jsonify, request
from werkzeug.security import check_password_hash

from .config import Config
from .db import get_connection

RUTA_TOKEN = "/api/auth/token"


def _ahora():
    return datetime.utcnow().replace(microsecond=0)


def _auditar(cur, codigo, id_cliente, inicio, detalle=None):
    """CU-05: guarda la solicitud en la bitácora."""
    cur.execute(
        "SELECT id_endpoint FROM endpoints WHERE ruta=%s AND metodo_http=%s",
        (RUTA_TOKEN, "POST"),
    )
    fila = cur.fetchone()
    cur.execute(
        "INSERT INTO solicitudes_auditoria (metodo_http, ruta, codigo_http, ip_origen,"
        " tiempo_respuesta_ms, detalle, id_cliente, id_endpoint) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        ("POST", RUTA_TOKEN, codigo, request.remote_addr,
         int((time.time() - inicio) * 1000), detalle,
         id_cliente, fila["id_endpoint"] if fila else None),
    )


def create_app():
    app = Flask(__name__)

    @app.post(RUTA_TOKEN)
    def obtener_token():
        inicio = time.time()
        datos = request.get_json(silent=True)
        # 1. Validar formato (flujo A1 -> 400)
        if (not isinstance(datos, dict)
                or not isinstance(datos.get("identificador"), str)
                or not isinstance(datos.get("secreto"), str)
                or not datos["identificador"].strip() or not datos["secreto"]):
            return jsonify(error="Se requieren identificador y secreto"), 400

        identificador = datos["identificador"].strip()
        secreto = datos["secreto"]

        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT c.*, r.nombre AS rol FROM clientes c"
                    " JOIN roles r ON r.id_rol=c.id_rol WHERE c.identificador=%s",
                    (identificador,),
                )
                cliente = cur.fetchone()

                # 2. Credenciales incorrectas (E1 -> 401)
                if cliente is None or not check_password_hash(cliente["secreto_hash"], secreto):
                    _auditar(cur, 401, cliente["id_cliente"] if cliente else None, inicio, "Credenciales incorrectas")
                    conn.commit()
                    return jsonify(error="Credenciales incorrectas"), 401

                # 3. Cliente deshabilitado o revocado (E2 -> 403)
                if cliente["estado"] != "activo":
                    _auditar(cur, 403, cliente["id_cliente"], inicio, "Cliente " + cliente["estado"])
                    conn.commit()
                    return jsonify(error="Cliente deshabilitado o revocado"), 403

                # 4. Generar el token JWT con los permisos del rol
                cur.execute(
                    "SELECT p.nombre FROM rol_permiso rp JOIN permisos p ON p.id_permiso=rp.id_permiso"
                    " WHERE rp.id_rol=%s ORDER BY p.nombre", (cliente["id_rol"],))
                permisos = [f["nombre"] for f in cur.fetchall()]
                ahora = _ahora()
                expira = ahora + timedelta(minutes=Config.TOKEN_MINUTES)
                jti = str(uuid.uuid4())
                token = jwt.encode(
                    {"sub": str(cliente["id_cliente"]), "jti": jti, "iat": ahora, "exp": expira,
                     "rol": cliente["rol"], "permisos": permisos},
                    Config.JWT_SECRET, algorithm="HS256")
                cur.execute(
                    "INSERT INTO tokens (jti, fecha_emision, fecha_expiracion, id_cliente) VALUES (%s,%s,%s,%s)",
                    (jti, ahora, expira, cliente["id_cliente"]))
                _auditar(cur, 200, cliente["id_cliente"], inicio)
                conn.commit()
            return jsonify(access_token=token, token_type="Bearer",
                           expires_in=Config.TOKEN_MINUTES * 60), 200
        finally:
            conn.close()

    return app
