# Backend image: Django API, and (same image) the scheduler.
# Two targets:  dev  = Django dev server with auto-reload + test tools
#               prod = Gunicorn, static files collected
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Build tools for the MySQL driver (mysqlclient), and curl for installing supercronic.
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev curl \
 && rm -rf /var/lib/apt/lists/*

# supercronic: cron built for containers (runs the weekly-update schedule in scheduler/crontab).
# Picks the right binary for the CPU: amd64 for laptops, arm64 for the AWS t4g server.
ARG TARGETARCH
ARG SUPERCRONIC_VERSION=v0.2.51
RUN set -eux; \
    case "${TARGETARCH:-amd64}" in \
      amd64) SHA1=1692066e350a88ff4d7d6474fe3c7a6c41ec5e89 ;; \
      arm64) SHA1=9d4c2000493215a1898502b2fc2dada3e8ea8c7a ;; \
      *) echo "Unsupported architecture: ${TARGETARCH}"; exit 1 ;; \
    esac; \
    BIN="supercronic-linux-${TARGETARCH:-amd64}"; \
    curl -fsSLO "https://github.com/aptible/supercronic/releases/download/${SUPERCRONIC_VERSION}/${BIN}"; \
    echo "${SHA1}  ${BIN}" | sha1sum -c -; \
    chmod +x "${BIN}"; \
    mv "${BIN}" /usr/local/bin/supercronic

WORKDIR /app
COPY requirements.txt requirements-mysql.txt requirements-dev.txt ./
RUN pip install -r requirements.txt -r requirements-mysql.txt

# ---------- Development ----------
FROM base AS dev
RUN pip install -r requirements-dev.txt
# The source code is mounted from your computer at /app (see docker-compose.yml).
EXPOSE 8000
# Starting the server applies database migrations first, so a fresh clone or a teammate's new
# migration is applied automatically. One-off commands (docker compose run backend pytest, ruff,
# makemigrations, ...) replace this command, so they never need the database unless they use it.
CMD ["sh", "-c", "python manage.py migrate --noinput && exec python manage.py runserver 0.0.0.0:8000"]

# ---------- Production ----------
FROM base AS prod
COPY . .
RUN DJANGO_SECRET_KEY=build-only DJANGO_DEBUG=false python manage.py collectstatic --noinput
RUN useradd --create-home --uid 1000 appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn config.wsgi:application --config gunicorn.conf.py"]
