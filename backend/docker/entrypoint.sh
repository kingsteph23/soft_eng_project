#!/bin/sh
# Runs before the container's main command.
# RUN_MIGRATIONS=true (set on the backend service only) applies database migrations first,
# so a fresh clone or a teammate's new migration is applied automatically on start.
set -e

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  echo "Applying database migrations..."
  python manage.py migrate --noinput
fi

exec "$@"
