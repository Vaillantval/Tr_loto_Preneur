#!/bin/sh
# Worker Celery de la file par défaut. Sans accès au stockage des fichiers
# (FILE_STORAGE=none, volume porté par le service web), il ne prend pas la file « files ».
set -e
QUEUES="default,files"
if [ "$FILE_STORAGE" = "none" ]; then
    QUEUES="default"
fi
exec celery -A config worker -l info --concurrency "${WORKER_CONCURRENCY:-2}" -Q "$QUEUES"
