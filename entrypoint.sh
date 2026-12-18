#!/bin/sh
set -e

echo "[entrypoint] Aplicando migrations..."

python manage.py migrate --noinput

echo "[entrypoint] Iniciando Gunicorn na porta 8000..."

exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 2 \
    --access-logfile - \
    --error-logfile -
