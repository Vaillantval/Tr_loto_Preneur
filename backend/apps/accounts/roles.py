"""Rôles de la plateforme, portés par des groupes Django (créés par migration)."""

SUPERADMIN = "superadmin"
ADMIN = "admin"
AUDITOR = "auditor"
FUND_MANAGER = "fund_manager"
SPONSOR = "sponsor"
PLAYER = "player"

ALL_ROLES = [SUPERADMIN, ADMIN, AUDITOR, FUND_MANAGER, SPONSOR, PLAYER]
STAFF_ROLES = {SUPERADMIN, ADMIN, AUDITOR, FUND_MANAGER}
