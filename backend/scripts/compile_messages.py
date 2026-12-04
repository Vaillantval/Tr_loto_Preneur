"""Compile les fichiers .po en .mo sans gettext (utilise polib).

Django n'active une langue que si un catalogue compilé existe : sans
locale/ht/LC_MESSAGES/django.mo, le kreyòl serait ignoré. Les .mo sont committés.

Usage : python scripts/compile_messages.py
"""

from pathlib import Path

import polib

LOCALE_DIR = Path(__file__).resolve().parent.parent / "locale"

for po_path in sorted(LOCALE_DIR.glob("*/LC_MESSAGES/*.po")):
    po = polib.pofile(str(po_path))
    po.save_as_mofile(str(po_path.with_suffix(".mo")))
    print(f"{po_path.relative_to(LOCALE_DIR)} → {po.percent_translated()}% traduit")
