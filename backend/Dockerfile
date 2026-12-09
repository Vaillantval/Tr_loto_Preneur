# Image unique du backend : web, worker, beat et file des retraits (même image, commande différente).
# Utilisée en local (docker-compose.yml à la racine) et sur Railway (railway*.json).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod

WORKDIR /app

# - postgresql-client-18 : pg_dump pour les sauvegardes nocturnes (apps/ops). La version du client
#   doit être >= celle du serveur ; 18 couvre PostgreSQL 16 (CI) et 18 (Railway).
# - gettext : compilemessages.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg gettext \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc \
        -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
    && . /etc/os-release \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-18 \
    && apt-get purge -y curl gnupg \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

# requirements.txt en production ; requirements-dev.txt en local (tests, ruff).
ARG REQUIREMENTS=requirements.txt
COPY requirements.txt requirements-dev.txt ./
RUN pip install --upgrade pip && pip install -r ${REQUIREMENTS}

COPY . .

# Fichiers statiques servis par WhiteNoise (clé factice : uniquement pour la construction).
RUN SECRET_KEY=build-only-not-secret ALLOWED_HOSTS=localhost python manage.py collectstatic --noinput

# Exécution en root : le volume Railway (monté sur /data, service web) appartient à root et un
# utilisateur non root ne pourrait pas y écrire (médias, documents privés, sauvegardes).
RUN mkdir -p media private_media backups

EXPOSE 8000
CMD ["sh", "-c", "gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 3 --timeout 60 --access-logfile -"]
