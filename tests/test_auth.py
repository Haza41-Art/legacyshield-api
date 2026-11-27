"""Pruebas de CU-01 / RF-01: POST /api/auth/token (usan la base de datos real)."""
import jwt
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.config import Config
from app.db import get_connection

SECRETO = "Secreto-Valido-123"
URL = "/api/auth/token"


def _sql(consulta, params=None):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(consulta, params)
        filas = cur.fetchall()
    conn.commit()
    conn.close()
    return filas


@pytest.fixture(autouse=True)
def clientes_de_prueba():
    """Crea clientes de prueba antes de cada prueba y los borra al terminar."""
    _sql("DELETE FROM clientes WHERE identificador LIKE 'test-%'")
    rol = _sql("SELECT id_rol FROM roles WHERE nombre='cliente_escritura'")[0]["id_rol"]
    for ident, estado in (("test-ok", "activo"), ("test-revocado", "revocado"), ("test-bloqueo", "activo")):
        _sql("INSERT INTO clientes (identificador, nombre, secreto_hash, estado, id_rol) VALUES (%s,%s,%s,%s,%s)",
             (ident, ident, generate_password_hash(SECRETO), estado, rol))
    yield
    _sql("DELETE FROM solicitudes_auditoria WHERE id_cliente IN"
         " (SELECT id_cliente FROM clientes WHERE identificador LIKE 'test-%')")
    _sql("DELETE FROM clientes WHERE identificador LIKE 'test-%'")


@pytest.fixture
def cliente():
    return create_app().test_client()


def _cliente_db(ident):
    return _sql("SELECT * FROM clientes WHERE identificador=%s", (ident,))[0]


def _auditoria(id_cliente):
    return _sql("SELECT codigo_http FROM solicitudes_auditoria WHERE id_cliente=%s ORDER BY id_solicitud", (id_cliente,))


# ---- Escenario correcto ----
def test_credenciales_correctas_devuelven_token(cliente):
    r = cliente.post(URL, json={"identificador": "test-ok", "secreto": SECRETO})
    assert r.status_code == 200
    cuerpo = r.get_json()
    assert cuerpo["token_type"] == "Bearer" and cuerpo["expires_in"] == Config.TOKEN_MINUTES * 60
    datos = jwt.decode(cuerpo["access_token"], Config.JWT_SECRET, algorithms=["HS256"])
    assert datos["rol"] == "cliente_escritura" and "escribir_registros" in datos["permisos"]
    c = _cliente_db("test-ok")
    assert _sql("SELECT 1 FROM tokens WHERE jti=%s AND id_cliente=%s", (datos["jti"], c["id_cliente"]))
    assert [a["codigo_http"] for a in _auditoria(c["id_cliente"])] == [200]


# ---- Escenarios con datos incorrectos ----
def test_secreto_incorrecto_devuelve_401_y_se_audita(cliente):
    r = cliente.post(URL, json={"identificador": "test-ok", "secreto": "otro-secreto"})
    assert r.status_code == 401
    c = _cliente_db("test-ok")
    assert c["intentos_fallidos"] == 1
    assert [a["codigo_http"] for a in _auditoria(c["id_cliente"])] == [401]


def test_cuerpo_incompleto_devuelve_400(cliente):
    assert cliente.post(URL, json={"identificador": "test-ok"}).status_code == 400
    assert cliente.post(URL, json={"identificador": "", "secreto": "x"}).status_code == 400
    assert cliente.post(URL, data="no es json").status_code == 400


def test_identificador_inexistente_no_revela_que_no_existe(cliente):
    inexistente = cliente.post(URL, json={"identificador": "test-no-existe", "secreto": SECRETO})
    existente = cliente.post(URL, json={"identificador": "test-ok", "secreto": "mal"})
    assert inexistente.status_code == existente.status_code == 401
    assert inexistente.get_json() == existente.get_json()


# ---- Condiciones especiales / flujos alternativos ----
def test_cliente_revocado_devuelve_403(cliente):
    r = cliente.post(URL, json={"identificador": "test-revocado", "secreto": SECRETO})
    assert r.status_code == 403


def test_bloqueo_temporal_tras_intentos_fallidos(cliente):
    for _ in range(5):
        assert cliente.post(URL, json={"identificador": "test-bloqueo", "secreto": "mal"}).status_code == 401
    r = cliente.post(URL, json={"identificador": "test-bloqueo", "secreto": SECRETO})  # secreto correcto, pero bloqueado
    assert r.status_code == 429
    assert _cliente_db("test-bloqueo")["bloqueado_hasta"] is not None


def test_solicitud_con_formato_incorrecto_tambien_se_audita(cliente):
    antes = _sql("SELECT COUNT(*) n FROM solicitudes_auditoria WHERE codigo_http=400")[0]["n"]
    cliente.post(URL, json={"identificador": "test-ok"})
    despues = _sql("SELECT COUNT(*) n FROM solicitudes_auditoria WHERE codigo_http=400")[0]["n"]
    assert despues == antes + 1
