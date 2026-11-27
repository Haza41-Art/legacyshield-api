"""Rutas protegidas: bitácora (CU-06) y administración de clientes (CU-07)."""
import secrets
from datetime import datetime, timedelta

import pymysql
from flask import g, jsonify, request
from werkzeug.security import generate_password_hash

from .seguridad import requiere_permiso

ESTADOS_HTTP = {"2xx": (200, 299), "4xx": (400, 499), "5xx": (500, 599)}
ESTADOS_CLIENTE = {"activo", "deshabilitado", "revocado"}
LIMITE_MAXIMO = 100


def registrar_rutas(app):

    # ---------- CU-06: consultar la bitácora ----------
    @app.get("/api/auditoria")
    @requiere_permiso("consultar_auditoria")
    def consultar_auditoria():
        cur = g.cur
        condiciones, params = [], []
        try:
            desde = datetime.strptime(request.args["desde"], "%Y-%m-%d") if "desde" in request.args else None
            hasta = datetime.strptime(request.args["hasta"], "%Y-%m-%d") if "hasta" in request.args else None
            pagina = int(request.args.get("pagina", 1))
            limite = int(request.args.get("limite", 20))
            filtro_cliente = int(request.args["id_cliente"]) if request.args.get("id_cliente") else None
        except ValueError:
            return jsonify(error="Parámetros con formato inválido"), 400
        if desde and hasta and desde > hasta:
            return jsonify(error="La fecha inicial es posterior a la final"), 400
        estado = request.args.get("estado")
        if estado and estado not in ESTADOS_HTTP:
            return jsonify(error="estado debe ser 2xx, 4xx o 5xx"), 400
        if pagina < 1 or limite < 1:
            return jsonify(error="pagina y limite deben ser positivos"), 400
        limite = min(limite, LIMITE_MAXIMO)
        if desde:
            condiciones.append("a.fecha_hora >= %s")
            params.append(desde)
        if hasta:
            condiciones.append("a.fecha_hora < %s")
            params.append(hasta + timedelta(days=1))
        if estado:
            condiciones.append("a.codigo_http BETWEEN %s AND %s")
            params.extend(ESTADOS_HTTP[estado])
        if filtro_cliente is not None:
            condiciones.append("a.id_cliente = %s")
            params.append(filtro_cliente)
        donde = (" WHERE " + " AND ".join(condiciones)) if condiciones else ""
        cur.execute("SELECT COUNT(*) AS n FROM solicitudes_auditoria a" + donde, params)
        total = cur.fetchone()["n"]
        cur.execute(
            "SELECT a.id_solicitud, a.fecha_hora, c.identificador AS cliente, a.metodo_http, a.ruta,"
            " a.codigo_http, a.tiempo_respuesta_ms, a.ip_origen FROM solicitudes_auditoria a"
            " LEFT JOIN clientes c ON c.id_cliente=a.id_cliente" + donde +
            " ORDER BY a.id_solicitud DESC LIMIT %s OFFSET %s", params + [limite, (pagina - 1) * limite])
        filas = cur.fetchall()
        for f in filas:
            f["fecha_hora"] = f["fecha_hora"].strftime("%Y-%m-%d %H:%M:%S")
        return jsonify(total=total, pagina=pagina, limite=limite, registros=filas), 200

    # ---------- CU-07: administrar clientes ----------
    @app.post("/api/clientes")
    @requiere_permiso("administrar_clientes")
    def registrar_cliente():
        datos = request.get_json(silent=True)
        if (not isinstance(datos, dict)
                or not all(isinstance(datos.get(k), str) and datos[k].strip() for k in ("identificador", "nombre", "rol"))
                or len(datos["identificador"]) > 60 or len(datos["nombre"]) > 100):
            return jsonify(error="Datos incompletos o inválidos"), 400
        cur = g.cur
        cur.execute("SELECT id_rol FROM roles WHERE nombre=%s", (datos["rol"],))
        rol = cur.fetchone()
        if not rol:
            return jsonify(error="El rol no existe"), 400
        secreto = secrets.token_urlsafe(18)
        try:
            cur.execute("INSERT INTO clientes (identificador, nombre, secreto_hash, id_rol) VALUES (%s,%s,%s,%s)",
                        (datos["identificador"].strip(), datos["nombre"].strip(), generate_password_hash(secreto), rol["id_rol"]))
        except pymysql.err.IntegrityError:
            return jsonify(error="El cliente ya existe"), 409
        return jsonify(id_cliente=cur.lastrowid, identificador=datos["identificador"].strip(), secreto=secreto,
                       aviso="Guarde el secreto: no se volverá a mostrar"), 201

    @app.patch("/api/clientes/<int:id_cliente>")
    @requiere_permiso("administrar_clientes")
    def cambiar_estado_cliente(id_cliente):
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict) or datos.get("estado") not in ESTADOS_CLIENTE:
            return jsonify(error="estado debe ser activo, deshabilitado o revocado"), 400
        cur = g.cur
        cur.execute("UPDATE clientes SET estado=%s WHERE id_cliente=%s", (datos["estado"], id_cliente))
        if cur.rowcount == 0:
            cur.execute("SELECT 1 FROM clientes WHERE id_cliente=%s", (id_cliente,))
            if not cur.fetchone():
                return jsonify(error="Cliente no encontrado"), 404
        if datos["estado"] != "activo":
            cur.execute("UPDATE tokens SET revocado=1 WHERE id_cliente=%s", (id_cliente,))
        return jsonify(id_cliente=id_cliente, estado=datos["estado"]), 200
