#!/bin/sh
set -e

python manage.py wait_for_db
python manage.py migrate_safely
python manage.py collectstatic --clear --noinput

exec "$@"
