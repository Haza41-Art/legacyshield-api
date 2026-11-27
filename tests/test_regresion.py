"""Pruebas de regresión de los defectos encontrados en la Actividad 07."""
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_connection

SECRETO = "Secreto-Valido-123"


def _sql(q, p=None):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(q, p)
        filas = cur.fetchall()
    conn.commit()
    conn.close()
    return filas


@pytest.fixture(autouse=True)
def cliente_de_prueba():
    _sql("DELETE FROM clientes WHERE identificador LIKE 'rg-%%'")
    for ident, rol in (("rg-minusculas", "cliente_lectura"), ("rg-admin", "administrador")):
        _sql("INSERT INTO clientes (identificador,nombre,secreto_hash,id_rol)"
             " VALUES (%s,%s,%s,(SELECT id_rol FROM roles WHERE nombre=%s))",
             (ident, ident, generate_password_hash(SECRETO), rol))
    yield
    _sql("DELETE FROM solicitudes_auditoria WHERE id_cliente IN"
         " (SELECT id_cliente FROM clientes WHERE identificador LIKE 'rg-%%')")
    _sql("DELETE FROM clientes WHERE identificador LIKE 'rg-%%'")


def test_bug01_identificador_distingue_mayusculas():
    c = create_app().test_client()
    assert c.post("/api/auth/token", json={"identificador": "RG-MINUSCULAS", "secreto": SECRETO}).status_code == 401
    assert c.post("/api/auth/token", json={"identificador": "rg-minusculas", "secreto": SECRETO}).status_code == 200


def test_bug02_filtro_id_cliente_solo_acepta_enteros():
    c = create_app().test_client()
    t = c.post("/api/auth/token", json={"identificador": "rg-admin", "secreto": SECRETO}).get_json()["access_token"]
    h = {"Authorization": "Bearer " + t}
    assert c.get("/api/auditoria?id_cliente=1%20OR%201=1", headers=h).status_code == 400
    assert c.get("/api/auditoria?id_cliente=1", headers=h).status_code == 200


def test_health_responde_ok_con_la_version():
    r = create_app().test_client().get("/health")
    assert r.status_code == 200
    cuerpo = r.get_json()
    assert cuerpo["estado"] == "ok" and cuerpo["version"] == open("VERSION").read().strip()
