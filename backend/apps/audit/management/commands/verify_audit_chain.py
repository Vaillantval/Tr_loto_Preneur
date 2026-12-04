from django.core.management.base import BaseCommand, CommandError

from apps.audit.services import verify_chain


class Command(BaseCommand):
    help = "Vérifie l'intégrité de la chaîne d'empreintes du journal d'audit."

    def handle(self, *args, **options):
        ok, bad_id = verify_chain()
        if not ok:
            where = f"à l'entrée #{bad_id}" if bad_id else "en tête de chaîne"
            raise CommandError(f"Chaîne d'audit rompue {where}.")
        self.stdout.write(self.style.SUCCESS("Chaîne d'audit intacte."))
