#!/bin/sh
# Démarrage du service web Railway.
#
# APP_PROCESSES=all : le site, les workers Celery (file par défaut et file des retraits) et
# Celery beat tournent dans ce seul service, qui porte le volume des fichiers déposés
# (un volume Railway ne se monte que sur un service). Si un processus s'arrête, tous
# s'arrêtent et Railway redémarre le service.
#
# Sinon : le site seul ; les workers et beat sont des services séparés (stockage R2).
set -e
if [ "$APP_PROCESSES" = "all" ]; then
    exec honcho -f Procfile.volume start
fi
exec gunicorn config.wsgi:application --bind "0.0.0.0:$PORT" --worker-class gthread \
    --workers 3 --threads 4 --timeout 60 --access-logfile -
