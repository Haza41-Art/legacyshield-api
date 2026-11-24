"""Configuración leída de variables de entorno (nunca se guardan secretos en el código)."""
import os


class Config:
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_USER = os.environ["DB_USER"]
    DB_PASSWORD = os.environ["DB_PASSWORD"]
    DB_NAME = os.environ.get("DB_NAME", "legacyshield")
    JWT_SECRET = os.environ["JWT_SECRET"]
    TOKEN_MINUTES = int(os.environ.get("TOKEN_MINUTES", "60"))
    MAX_INTENTOS = int(os.environ.get("MAX_INTENTOS", "5"))
    MINUTOS_BLOQUEO = int(os.environ.get("MINUTOS_BLOQUEO", "15"))
