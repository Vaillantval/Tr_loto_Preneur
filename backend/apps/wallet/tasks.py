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
    return len(problems)
