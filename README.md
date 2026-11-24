# LegacyShield API

Capa de integración segura (API REST) para sistemas legados. Proyecto de Ingeniería de Software, L.I. Informática, UAEM.

## Funcionalidad implementada (Actividad 06)
- **CU-01 / RF-01** – Autenticación de clientes: `POST /api/auth/token` (JWT).

## Requisitos
Python 3.10+, MySQL 8 (o MariaDB 10.6+).

## Puesta en marcha
1. Crear la base de datos: `mysql -u root -p < db/legacyshield_db.sql`
2. Crear un usuario de MySQL con permisos sobre `legacyshield` (no usar root).
3. `cp .env.example .env` y llenar los valores. Cargar las variables en la terminal.
4. `pip install -r requirements.txt`
5. Crear un cliente de prueba: `python create_client.py app-demo "App de demo" cliente_lectura` (pide el secreto por teclado).
6. Ejecutar: `flask --app app run`
7. Pruebas: `pytest -v`
