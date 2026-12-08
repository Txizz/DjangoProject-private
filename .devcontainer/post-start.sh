#!/bin/bash
# Sobe o servidor Django em segundo plano toda vez que o Codespace inicia.
cd "$(dirname "$0")/.." || exit 0
python manage.py migrate --noinput > /tmp/django-migrate.log 2>&1
setsid nohup python manage.py runserver 0.0.0.0:8000 > /tmp/django-runserver.log 2>&1 < /dev/null &
echo "Servidor Django iniciado na porta 8000 (log em /tmp/django-runserver.log)"
