#!/bin/sh
set -e

python manage.py migrate --noinput

# Crea/actualiza niveles y carga preguntas iniciales (idempotente).
python manage.py crear_niveles
python manage.py cargar_preguntas

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8080}" \
    --workers 2 \
    --threads 4 \
    --timeout 300
