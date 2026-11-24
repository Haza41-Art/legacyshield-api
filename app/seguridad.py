"""Verificación del token JWT y de los permisos (RF-01)."""
import time
from functools import wraps

import jwt
from flask import g, jsonify, make_response, request

from . import auditoria
from .config import Config
from .db import get_connection


def requiere_permiso(permiso):
    """Protege una ruta: exige un token válido que incluya el permiso indicado."""
    def decorador(funcion):
        @wraps(funcion)
        def interno(*args, **kwargs):
            inicio = time.time()
            conn = get_connection()
            id_cliente, codigo, respuesta = None, 200, None
            try:
                with conn.cursor() as cur:
                    cabecera = request.headers.get("Authorization", "")
                    if not cabecera.startswith("Bearer "):
                        codigo, respuesta = 401, (jsonify(error="Token requerido"), 401)
                    else:
                        try:
                            datos = jwt.decode(cabecera[7:], Config.JWT_SECRET, algorithms=["HS256"])
                        except jwt.PyJWTError:
                            datos = None
                            codigo, respuesta = 401, (jsonify(error="Token inválido o vencido"), 401)
                        if datos is not None:
                            id_cliente = int(datos["sub"])
                            cur.execute("SELECT t.revocado, c.estado FROM tokens t JOIN clientes c ON c.id_cliente=t.id_cliente"
                                        " WHERE t.jti=%s", (datos["jti"],))
                            fila = cur.fetchone()
                            if not fila or fila["revocado"] or fila["estado"] != "activo":
                                codigo, respuesta = 401, (jsonify(error="Token inválido o vencido"), 401)
                            elif permiso not in datos.get("permisos", []):
                                codigo, respuesta = 403, (jsonify(error="Permiso insuficiente"), 403)
                    if respuesta is None:
                        g.id_cliente, g.cur, g.conn = id_cliente, cur, conn
                        respuesta = funcion(*args, **kwargs)
                        codigo = make_response(respuesta).status_code
                    auditoria.registrar(cur, request.method, request.path, codigo, id_cliente, inicio)
                    conn.commit()
                return respuesta
            finally:
                conn.close()
        return interno
    return decorador
