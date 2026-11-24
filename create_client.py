"""Crea un cliente autorizado (alta manual de apoyo para CU-07). Uso:
   python create_client.py <identificador> "<nombre>" <rol>
El secreto se pide por teclado; en la base solo se guarda su hash."""
import getpass
import sys

from werkzeug.security import generate_password_hash

from app.db import get_connection

if len(sys.argv) != 4:
    sys.exit('Uso: python create_client.py <identificador> "<nombre>" <rol>')
identificador, nombre, rol = sys.argv[1:]
secreto = getpass.getpass("Secreto del cliente: ")
if len(secreto) < 8:
    sys.exit("El secreto debe tener al menos 8 caracteres.")
conn = get_connection()
with conn.cursor() as cur:
    cur.execute("SELECT id_rol FROM roles WHERE nombre=%s", (rol,))
    fila = cur.fetchone()
    if not fila:
        sys.exit("El rol no existe.")
    cur.execute(
        "INSERT INTO clientes (identificador, nombre, secreto_hash, id_rol) VALUES (%s,%s,%s,%s)",
        (identificador, nombre, generate_password_hash(secreto), fila["id_rol"]))
conn.commit()
print("Cliente creado.")
