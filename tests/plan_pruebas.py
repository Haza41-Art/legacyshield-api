"""Plan de pruebas de la Actividad 07. Ejecuta cada caso de prueba (CP) contra la aplicación y la base de datos
reales y guarda el resultado en un archivo JSON. No se ajustan los resultados: si un caso falla, se registra como Fallida.
Uso:  python -m tests.plan_pruebas resultados_1.json"""
import json
import sys
import time
from datetime import datetime, timedelta, timezone

import jwt
from werkzeug.security import generate_password_hash

from app import create_app
from app.config import Config
from app.db import get_connection

SECRETO = "Secreto-Valido-123"
LOGIN, AUD, CLI = "/api/auth/token", "/api/auditoria", "/api/clientes"
RESULTADOS = []


def sql(q, p=None):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(q, p)
        filas = cur.fetchall()
    conn.commit()
    conn.close()
    return filas


def preparar():
    limpiar()
    for ident, rol, estado in (("pt-admin", "administrador", "activo"), ("pt-lectura", "cliente_lectura", "activo"),
                               ("pt-escritura", "cliente_escritura", "activo"), ("pt-revocado", "cliente_lectura", "revocado"),
                               ("x" * 60, "cliente_lectura", "activo"), ("pt-secreto128", "cliente_lectura", "activo")):
        sql("INSERT INTO clientes (identificador,nombre,secreto_hash,estado,id_rol) VALUES (%s,%s,%s,%s,(SELECT id_rol FROM roles WHERE nombre=%s))",
            (ident, ident, generate_password_hash(SECRETO if ident != "pt-secreto128" else "S" * 128), estado, rol))


def limpiar():
    sql("DELETE FROM solicitudes_auditoria WHERE id_cliente IN (SELECT id_cliente FROM clientes WHERE identificador LIKE 'pt-%%' OR identificador LIKE 'xxxx%%' OR identificador LIKE 'nuevo-%%')")
    sql("DELETE FROM clientes WHERE identificador LIKE 'pt-%%' OR identificador LIKE 'xxxx%%' OR identificador LIKE 'nuevo-%%'")


def token(c, ident, secreto=SECRETO):
    r = c.post(LOGIN, json={"identificador": ident, "secreto": secreto})
    assert r.status_code == 200, f"no se pudo autenticar {ident}: {r.status_code}"
    return r.get_json()["access_token"]


def auth(t):
    return {"Authorization": "Bearer " + t}


def caso(cp, funcion, nombre, req, esperado, ejecutar):
    """Ejecuta un caso y registra el resultado real tal como ocurrió."""
    try:
        obtenido, ok = ejecutar()
    except Exception as e:  # un error inesperado también es un resultado
        obtenido, ok = f"Error inesperado: {type(e).__name__}: {str(e)[:90]}", False
    RESULTADOS.append(dict(cp=cp, funcionalidad=funcion, nombre=nombre, req=req, esperado=esperado,
                           obtenido=obtenido, estado="Aprobada" if ok else "Fallida"))
    print(("OK   " if ok else "FALLA"), cp, "-", nombre, "->", obtenido)


def main(salida):
    app = create_app()
    c = app.test_client()
    preparar()
    F1, F2, F3 = "Inicio de sesión", "Consulta de bitácora", "Administración de clientes"

    # ===================== F1: Inicio de sesión (RF-01, CU-01) =====================
    def cp01():
        r = c.post(LOGIN, json={"identificador": "pt-lectura", "secreto": SECRETO})
        return f"HTTP {r.status_code}, token_type={r.get_json().get('token_type')}", r.status_code == 200 and "access_token" in r.get_json()
    caso("CP-01", F1, "Credenciales correctas", "RF-01", "HTTP 200 y token JWT", cp01)

    def cp02():
        r = c.post(LOGIN, json={"identificador": "pt-lectura", "secreto": "incorrecto"})
        return f"HTTP {r.status_code}", r.status_code == 401
    caso("CP-02", F1, "Secreto incorrecto", "RF-01", "HTTP 401", cp02)

    def cp03():
        r = c.post(LOGIN, json={"identificador": "", "secreto": SECRETO})
        return f"HTTP {r.status_code}", r.status_code == 400
    caso("CP-03", F1, "Campo obligatorio vacío", "RF-01", "HTTP 400", cp03)

    def cp04():
        r1 = c.post(LOGIN, json={"identificador": "x" * 60, "secreto": SECRETO})
        r2 = c.post(LOGIN, json={"identificador": "x" * 61, "secreto": SECRETO})
        return f"60 caracteres: HTTP {r1.status_code}; 61 caracteres: HTTP {r2.status_code}", r1.status_code == 200 and r2.status_code == 400
    caso("CP-04", F1, "Límite: identificador de 60 y 61 caracteres", "RF-01", "60 caracteres: 200; 61 caracteres: 400", cp04)

    def cp05():
        r1 = c.post(LOGIN, json={"identificador": "pt-secreto128", "secreto": "S" * 128})
        r2 = c.post(LOGIN, json={"identificador": "pt-secreto128", "secreto": "S" * 129})
        return f"128 caracteres: HTTP {r1.status_code}; 129 caracteres: HTTP {r2.status_code}", r1.status_code == 200 and r2.status_code == 400
    caso("CP-05", F1, "Límite: secreto de 128 y 129 caracteres", "RF-01", "128 caracteres: 200; 129 caracteres: 400", cp05)

    def cp06():
        r = c.post(LOGIN, json={"identificador": "pt-revocado", "secreto": SECRETO})
        return f"HTTP {r.status_code}", r.status_code == 403
    caso("CP-06", F1, "Cliente revocado", "RF-01", "HTTP 403", cp06)

    def cp07():
        r = c.post(LOGIN, json={"identificador": "PT-LECTURA", "secreto": SECRETO})
        return f"HTTP {r.status_code}", r.status_code == 401
    caso("CP-07", F1, "Identificador con otra capitalización (PT-LECTURA)", "RF-01", "HTTP 401 (los identificadores distinguen mayúsculas)", cp07)

    # ===================== F2: Consulta de bitácora (RF-04, RF-01, CU-06) =====================
    t_admin, t_lect = token(c, "pt-admin"), token(c, "pt-lectura")
    c.post(LOGIN, json={"identificador": "pt-lectura", "secreto": "mal"})  # asegura al menos un 401 reciente

    def cp08():
        r = c.get(AUD, headers=auth(t_admin))
        b = r.get_json()
        campos = {"fecha_hora", "cliente", "metodo_http", "ruta", "codigo_http", "tiempo_respuesta_ms", "ip_origen"}
        ok = r.status_code == 200 and b["total"] > 0 and campos <= set(b["registros"][0])
        return f"HTTP {r.status_code}, total={b.get('total')}, campos completos={campos <= set(b['registros'][0])}", ok
    caso("CP-08", F2, "Administrador consulta la bitácora", "RF-04", "HTTP 200 con registros que incluyen fecha, cliente, método, ruta, código, tiempo e IP", cp08)

    def cp09():
        r = c.get(AUD)
        return f"HTTP {r.status_code}", r.status_code == 401
    caso("CP-09", F2, "Consulta sin token", "RF-01", "HTTP 401", cp09)

    def cp10():
        r = c.get(AUD, headers=auth(t_lect))
        return f"HTTP {r.status_code}", r.status_code == 403
    caso("CP-10", F2, "Cliente sin permiso consulta la bitácora", "RF-01", "HTTP 403", cp10)

    def cp11():
        r = c.get(AUD + "?estado=4xx&limite=100", headers=auth(t_admin))
        b = r.get_json()
        codigos = {x["codigo_http"] for x in b["registros"]}
        return f"HTTP {r.status_code}, códigos devueltos={sorted(codigos)}", r.status_code == 200 and codigos and all(400 <= x < 500 for x in codigos)
    caso("CP-11", F2, "Filtro por estado 4xx", "RF-04", "Solo registros con código 400 a 499", cp11)

    def cp12():
        r1 = c.get(AUD + "?desde=2026-12-31&hasta=2026-01-01", headers=auth(t_admin))
        r2 = c.get(AUD + "?desde=hoy", headers=auth(t_admin))
        return f"rango invertido: HTTP {r1.status_code}; fecha mal escrita: HTTP {r2.status_code}", r1.status_code == 400 and r2.status_code == 400
    caso("CP-12", F2, "Fechas inválidas", "RF-04", "HTTP 400 en ambos casos", cp12)

    def cp13():
        r = c.get(AUD + "?limite=1000000", headers=auth(t_admin))
        b = r.get_json()
        return f"HTTP {r.status_code}, registros devueltos={len(b['registros'])}, limite aplicado={b.get('limite')}", r.status_code == 200 and len(b["registros"]) <= 100
    caso("CP-13", F2, "Límite: pedir un millón de registros", "RNF-02", "La API limita la página a 100 registros", cp13)

    def cp14():
        r = c.get(AUD + "?desde=2001-01-01&hasta=2001-01-02", headers=auth(t_admin))
        b = r.get_json()
        return f"HTTP {r.status_code}, total={b.get('total')}, registros={len(b.get('registros', []))}", r.status_code == 200 and b["total"] == 0 and b["registros"] == []
    caso("CP-14", F2, "Búsqueda sin resultados", "RF-04", "HTTP 200 con lista vacía", cp14)

    def cp15():
        ahora = datetime.now(timezone.utc)
        vencido = jwt.encode({"sub": "1", "jti": "x", "iat": ahora - timedelta(hours=2), "exp": ahora - timedelta(hours=1),
                              "permisos": ["consultar_auditoria"]}, Config.JWT_SECRET, algorithm="HS256")
        r = c.get(AUD, headers=auth(vencido))
        return f"HTTP {r.status_code}", r.status_code == 401
    caso("CP-15", F2, "Token vencido", "RF-01", "HTTP 401", cp15)

    # ===================== F3: Administración de clientes (RF-01, CU-07) =====================
    def cp16():
        r = c.post(CLI, json={"identificador": "nuevo-app-01", "nombre": "App nueva", "rol": "cliente_lectura"}, headers=auth(t_admin))
        b = r.get_json()
        hash_ = sql("SELECT secreto_hash FROM clientes WHERE identificador='nuevo-app-01'")
        guardado_ok = bool(hash_) and hash_[0]["secreto_hash"] != b.get("secreto")
        r2 = c.post(LOGIN, json={"identificador": "nuevo-app-01", "secreto": b.get("secreto", "")})
        return f"HTTP {r.status_code}, secreto entregado={'secreto' in b}, hash≠secreto={guardado_ok}, login con el secreto: HTTP {r2.status_code}", r.status_code == 201 and guardado_ok and r2.status_code == 200
    caso("CP-16", F3, "Registrar un cliente con datos válidos", "RF-01", "HTTP 201, secreto mostrado una vez, guardado como hash y el cliente puede autenticarse", cp16)

    def cp17():
        r = c.post(CLI, json={"identificador": "nuevo-app-01", "nombre": "Duplicado", "rol": "cliente_lectura"}, headers=auth(t_admin))
        return f"HTTP {r.status_code}", r.status_code == 409
    caso("CP-17", F3, "Registrar un identificador duplicado", "RF-01", "HTTP 409", cp17)

    def cp18():
        r1 = c.post(CLI, json={"identificador": "nuevo-app-02", "nombre": "X", "rol": "rol_que_no_existe"}, headers=auth(t_admin))
        r2 = c.post(CLI, json={"identificador": "nuevo-app-03", "rol": "cliente_lectura"}, headers=auth(t_admin))
        return f"rol inexistente: HTTP {r1.status_code}; falta nombre: HTTP {r2.status_code}", r1.status_code == 400 and r2.status_code == 400
    caso("CP-18", F3, "Datos inválidos al registrar", "RF-01", "HTTP 400 en ambos casos", cp18)

    def cp19():
        t = token(c, "pt-escritura")
        r = c.post(CLI, json={"identificador": "nuevo-app-04", "nombre": "X", "rol": "cliente_lectura"}, headers=auth(t))
        existe = bool(sql("SELECT 1 FROM clientes WHERE identificador='nuevo-app-04'"))
        return f"HTTP {r.status_code}, cliente creado={existe}", r.status_code == 403 and not existe
    caso("CP-19", F3, "Usuario sin permisos intenta registrar un cliente", "RF-01", "HTTP 403 y el cliente no se crea", cp19)

    def cp20():
        r0 = c.post(CLI, json={"identificador": "nuevo-app-05", "nombre": "Para revocar", "rol": "administrador"}, headers=auth(t_admin))
        b0 = r0.get_json()
        t = token(c, "nuevo-app-05", b0["secreto"])
        antes = c.get(AUD, headers=auth(t)).status_code
        rv = c.patch(f"{CLI}/{b0['id_cliente']}", json={"estado": "revocado"}, headers=auth(t_admin))
        despues = c.get(AUD, headers=auth(t)).status_code
        login = c.post(LOGIN, json={"identificador": "nuevo-app-05", "secreto": b0["secreto"]}).status_code
        return f"antes: {antes}; revocar: {rv.status_code}; token después: {despues}; login después: {login}", (antes, rv.status_code, despues, login) == (200, 200, 401, 403)
    caso("CP-20", F3, "Revocar un cliente con un token vigente", "RF-01", "Antes 200; revocar 200; el token deja de valer (401); el login da 403", cp20)

    def cp21():
        r1 = c.post(CLI, json={"identificador": "nuevo-" + "a" * 54, "nombre": "L60", "rol": "cliente_lectura"}, headers=auth(t_admin))
        r2 = c.post(CLI, json={"identificador": "nuevo-" + "a" * 55, "nombre": "L61", "rol": "cliente_lectura"}, headers=auth(t_admin))
        return f"60 caracteres: HTTP {r1.status_code}; 61 caracteres: HTTP {r2.status_code}", r1.status_code == 201 and r2.status_code == 400
    caso("CP-21", F3, "Límite: identificador de 60 y 61 caracteres", "RF-01", "60 caracteres: 201; 61 caracteres: 400", cp21)

    # ===================== Pruebas no funcionales =====================
    NF = {}
    # Seguridad básica
    seg = []
    r = c.post(LOGIN, json={"identificador": "' OR '1'='1' -- ", "secreto": "x"})
    seg.append(("Inyección SQL en el identificador del login", r.status_code, 401))
    r = c.get(AUD + "?id_cliente=1%20OR%201=1", headers=auth(t_admin))
    seg.append(("Entrada no numérica en el filtro id_cliente (1 OR 1=1)", r.status_code, 400))
    falso = jwt.encode({"sub": "1", "jti": "x", "permisos": ["consultar_auditoria"], "exp": int(time.time()) + 600}, "otra-clave", algorithm="HS256")
    r = c.get(AUD, headers=auth(falso))
    seg.append(("Token firmado con otra clave", r.status_code, 401))
    partes = t_admin.split(".")
    r = c.get(AUD, headers=auth(partes[0] + "." + partes[1] + "."))
    seg.append(("Token sin firma (alg none)", r.status_code, 401))
    r = c.get(AUD + "?limite=-5", headers=auth(t_admin))
    seg.append(("Parámetro de página negativo", r.status_code, 400))
    NF["seguridad"] = [dict(prueba=a, obtenido=str(o), esperado=str(e), estado="Aprobada" if str(o) == str(e) else "Fallida") for a, o, e in seg]
    # Rendimiento básico (RNF-02: menos de 500 ms)

    def medir(n, f):
        t = []
        for _ in range(n):
            i = time.perf_counter()
            f()
            t.append((time.perf_counter() - i) * 1000)
        t.sort()
        return dict(n=n, media=round(sum(t) / n), p95=round(t[int(n * 0.95) - 1]), maximo=round(t[-1]))
    NF["rendimiento"] = {"POST /api/auth/token": medir(30, lambda: c.post(LOGIN, json={"identificador": "pt-escritura", "secreto": SECRETO})),
                         "GET /api/auditoria": medir(50, lambda: c.get(AUD + "?limite=20", headers=auth(t_admin)))}
    limpiar()
    json.dump(dict(fecha=datetime.now().strftime("%Y-%m-%d %H:%M"), casos=RESULTADOS, no_funcionales=NF), open(salida, "w"), ensure_ascii=False, indent=1)
    ap = sum(1 for x in RESULTADOS if x["estado"] == "Aprobada")
    print(f"\nResumen: {ap} aprobadas, {len(RESULTADOS) - ap} fallidas de {len(RESULTADOS)}")
    print("NF seguridad:", [(x['prueba'], x['estado']) for x in NF['seguridad']])
    print("NF rendimiento:", NF["rendimiento"])
    return len(RESULTADOS) - ap


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1] if len(sys.argv) > 1 else "resultados.json") else 0)
