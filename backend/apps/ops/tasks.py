from celery import shared_task

from . import services


@shared_task
def nightly_backup():
    if not services.database_is_postgres():
        return None
    backup = services.backup_database()
    services.purge_backups()
    return backup.status


@shared_task
def check_overdue_draws():
    services.check_pending_files()
    return len(services.check_overdue_draws())


@shared_task
def verify_audit_chain():
    return services.verify_audit_chain()
