"""Contrôle des fichiers envoyés : extension autorisée ET contenu réel cohérent.

Un fichier HTML renommé en .pdf, un SVG (qui peut contenir du script) ou un exécutable sont
refusés : seule la signature binaire du début du fichier fait foi."""

from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible
from django.utils.translation import gettext_lazy as _

SIGNATURES = {
    "pdf": [(0, b"%PDF-")],
    "jpg": [(0, b"\xff\xd8\xff")],
    "jpeg": [(0, b"\xff\xd8\xff")],
    "png": [(0, b"\x89PNG\r\n\x1a\n")],
    "mp4": [(4, b"ftyp")],
    "mov": [(4, b"ftyp"), (4, b"moov"), (4, b"wide")],
    "webm": [(0, b"\x1a\x45\xdf\xa3")],
    "apk": [(0, b"PK\x03\x04")],  # archive ZIP
}
DOCUMENTS = ("pdf", "jpg", "jpeg", "png")
IMAGES = ("jpg", "jpeg", "png")
VIDEOS = ("mp4", "mov", "webm")


def extension_of(file) -> str:
    name = getattr(file, "name", "") or ""
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _head(file, size=16) -> bytes:
    position = file.tell() if hasattr(file, "tell") else 0
    file.seek(0)
    head = file.read(size)
    file.seek(position)
    return head if isinstance(head, bytes) else head.encode()


@deconstructible
class FileTypeValidator:
    def __init__(self, allowed=DOCUMENTS):
        self.allowed = tuple(allowed)

    def __call__(self, file):
        extension = extension_of(file)
        if extension not in self.allowed:
            raise ValidationError(
                _("Type de fichier non autorisé. Formats acceptés : %(formats)s."),
                code="file_type",
                params={"formats": ", ".join(self.allowed)},
            )
        head = _head(file)
        if not any(
            head[offset : offset + len(magic)] == magic for offset, magic in SIGNATURES[extension]
        ):
            raise ValidationError(
                _("Le contenu du fichier ne correspond pas à son extension."),
                code="file_content",
            )

    def __eq__(self, other):
        return isinstance(other, FileTypeValidator) and self.allowed == other.allowed


validate_document = FileTypeValidator(DOCUMENTS)
validate_image = FileTypeValidator(IMAGES)
validate_video = FileTypeValidator(VIDEOS)

validate_apk = FileTypeValidator(("apk",))
