from django.core.management.base import BaseCommand, CommandError

from apps.wallet.services import check_ledger


class Command(BaseCommand):
    help = "Vérifie le registre : écritures équilibrées, empreintes, comptes joueurs positifs."

    def handle(self, *args, **options):
        problems = check_ledger()
        for problem in problems:
            self.stderr.write(problem)
        if problems:
            raise CommandError(f"{len(problems)} anomalie(s) dans le registre.")
        self.stdout.write(self.style.SUCCESS("Registre cohérent."))
