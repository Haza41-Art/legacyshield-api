"""Punto de entrada para servidores WSGI: gunicorn -c gunicorn.conf.py wsgi:app"""
from app import create_app

app = create_app()
