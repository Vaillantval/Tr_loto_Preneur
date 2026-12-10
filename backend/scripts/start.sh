#!/bin/sh
# Démarrage du service web Railway (APP_PROCESSES) :
#
#   web+files  volume découpé (recommandé) : le site et le worker de la file « files »
#              (PDF, sauvegardes) dans le service qui porte le volume ; worker, withdrawals
#              et beat sont des services séparés avec FILE_STORAGE=none.
#   all        service unique : site, workers (default, files, withdrawals) et beat.
#   (vide)     le site seul (stockage R2, workers séparés).
#
# Avec honcho, si un processus s'arrête, tous s'arrêtent et Railway redémarre le service.
set -e
case "$APP_PROCESSES" in
    all) exec honcho -f Procfile.volume start ;;
    web+files) exec honcho -f Procfile.web start ;;
esac
exec gunicorn config.wsgi:application --bind "0.0.0.0:$PORT" --worker-class gthread \
    --workers 3 --threads 4 --timeout 60 --access-logfile -
