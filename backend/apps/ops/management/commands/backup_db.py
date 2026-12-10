from django.core.management.base import BaseCommand

from apps.ops.services import backup_database, purge_backups


class Command(BaseCommand):
    help = "Sauvegarde PostgreSQL (pg_dump) vers le stockage des sauvegardes, puis rétention."

    def handle(self, *args, **options):
        backup = backup_database()
        purged = purge_backups()
        self.stdout.write(
            f"{backup.status} : {backup.name} ({backup.size} octets) ; {purged} purgée(s)"
        )
