#!/bin/sh
set -e

python manage.py migrate --noinput

# Si la base de datos está vacía, crea materias/niveles y carga las preguntas iniciales.
python manage.py shell -c "
from aprendizaje.models import Materia
if not Materia.objects.exists():
    from django.core.management import call_command
    call_command('crear_niveles')
    call_command('cargar_preguntas')
"

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8080}" \
    --workers 2 \
    --threads 4 \
    --timeout 300
