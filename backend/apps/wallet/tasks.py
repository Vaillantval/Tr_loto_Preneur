import logging

from celery import shared_task

from apps.audit.services import record

from .services import check_ledger

logger = logging.getLogger(__name__)


@shared_task
def check_ledger_task():
    """Contrôle nocturne du registre ; toute anomalie est journalisée et auditée."""
    problems = check_ledger()
    if problems:
        logger.error("Anomalies du registre : %s", problems)
        record("ledger.check_failed", after={"problems": problems[:50]})
        from apps.ops.alerts import raise_alert

        raise_alert(
            "ledger_mismatch",
            "Écart dans le registre comptable",
            f"{len(problems)} anomalie(s) détectée(s) par check_ledger :\n"
            + "\n".join(str(p) for p in problems[:20]),
        )
    return len(problems)
