"""Contrôles de configuration, exécutés à chaque commande (dont `migrate` en pre-deploy :
une configuration dangereuse bloque le déploiement)."""

from django.conf import settings
from django.core.checks import Error, Tags, register


@register(Tags.security)
def private_storage_not_public(app_configs, **kwargs):
    """Le bucket des médias publics est servi par un domaine public : tout ce qu'il contient
    est lisible. Les documents privés (KYC, Fonds, PV) et les sauvegardes doivent être ailleurs."""
    public = getattr(settings, "R2_BUCKET_NAME", "")
    if not public or not getattr(settings, "R2_PUBLIC_DOMAIN", ""):
        return []
    shared = [
        name
        for name in ("R2_PRIVATE_BUCKET_NAME", "R2_BACKUP_BUCKET_NAME")
        if getattr(settings, name, "") == public
    ]
    if not shared:
        return []
    return [
        Error(
            f"{', '.join(shared)} = R2_BUCKET_NAME alors que ce bucket est public "
            "(R2_PUBLIC_DOMAIN) : documents privés et sauvegardes seraient accessibles à tous.",
            hint="Créer un bucket R2 privé et le déclarer dans R2_PRIVATE_BUCKET_NAME.",
            id="core.E001",
        )
    ]
