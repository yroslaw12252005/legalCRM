#!/bin/bash
cd /opt/build

python manage.py collectstatic --noinput
python manage.py migrate --noinput

PORT=${PORT:-8000}
daphne -b 0.0.0.0 -p "$PORT" legalCRM.asgi:application
