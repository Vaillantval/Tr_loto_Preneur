"""Stockage local des documents privés, avec des liens signés qui expirent.

Équivalent, sur un volume Railway, des URL pré-signées de R2 : `url()` ajoute une signature
horodatée vérifiée par `apps.core.media.private_media`. Un lien copié ne sert que
`PRIVATE_URL_MAX_AGE` secondes.
"""

from urllib.parse import quote, urlencode

from django.conf import settings
from django.core import signing
from django.core.files.storage import FileSystemStorage

SALT = "private-media"


def signer():
    return signing.TimestampSigner(salt=SALT)


def sign_path(name):
    """Renvoie le jeton `horodatage:signature` du chemin `name`."""
    return signer().sign(name).rsplit(":", 2)[-2:]


def check_signature(name, token, max_age=None):
    """Vrai si `token` signe `name` et n'a pas expiré."""
    try:
        signer().unsign(f"{name}:{token}", max_age=max_age or settings.PRIVATE_URL_MAX_AGE)
    except signing.BadSignature:
        return False
    return True


class SignedFileSystemStorage(FileSystemStorage):
    def url(self, name):
        name = name.replace("\\", "/")
        timestamp, signature = sign_path(name)
        query = urlencode({"t": f"{timestamp}:{signature}"})
        return f"{self.base_url}{quote(name)}?{query}"


class StorageUnavailable(RuntimeError):
    """Écriture ou lecture de fichier depuis un service qui n'a pas le volume."""


class _NoAccessMixin:
    """Services Railway sans volume (`FILE_STORAGE=none`) : toute lecture ou écriture de
    fichier échoue bruyamment au lieu de finir sur un disque éphémère. Les URL restent
    calculables (notifications, API)."""

    def _refuse(self, *args, **kwargs):
        raise StorageUnavailable(
            "Ce service n'a pas accès au stockage des fichiers (FILE_STORAGE=none) : "
            "router la tâche vers la file « files »."
        )

    _save = _open = delete = _refuse


class NoAccessFileSystemStorage(_NoAccessMixin, FileSystemStorage):
    pass


class NoAccessSignedFileSystemStorage(_NoAccessMixin, SignedFileSystemStorage):
    pass
