# Imagen del servicio (propuesta; no se pudo probar en el entorno de desarrollo del equipo).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/legacyshield
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY wsgi.py gunicorn.conf.py VERSION ./
RUN useradd --system --no-create-home appuser
USER appuser
ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
HEALTHCHECK CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/health')"
CMD ["gunicorn", "-c", "gunicorn.conf.py", "wsgi:app"]
