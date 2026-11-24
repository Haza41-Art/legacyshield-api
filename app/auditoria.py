"""CU-05: registro de solicitudes en la bitácora de auditoría."""
import logging
import time

from flask import request

log = logging.getLogger(__name__)


def registrar(cur, metodo, ruta, codigo, id_cliente, inicio, detalle=None):
    """Guarda la solicitud. Si falla, no detiene la respuesta (CU-05, E1)."""
    try:
        cur.execute("SELECT id_endpoint FROM endpoints WHERE ruta=%s AND metodo_http=%s", (ruta, metodo))
        fila = cur.fetchone()
        cur.execute(
            "INSERT INTO solicitudes_auditoria (metodo_http, ruta, codigo_http, ip_origen,"
            " tiempo_respuesta_ms, detalle, id_cliente, id_endpoint) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (metodo, ruta, codigo, request.remote_addr, int((time.time() - inicio) * 1000),
             detalle, id_cliente, fila["id_endpoint"] if fila else None))
    except Exception:
        log.exception("No se pudo escribir en la bitácora de auditoría")
