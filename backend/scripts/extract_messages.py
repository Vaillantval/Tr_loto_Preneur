"""Extrait les chaînes traduisibles et les ajoute aux catalogues .po (sans gettext).

Repère `_("...")`, `gettext(...)`, `gettext_lazy(...)` et `gettext_noop(...)` dans le code
Python (analyse syntaxique : les chaînes sur plusieurs lignes sont reconnues) et
`{% translate "..." %}` / `{% trans "..." %}` dans les gabarits. Les entrées existantes et leurs
traductions sont conservées ; les nouvelles sont ajoutées vides (en français : msgstr = msgid).

Usage : python scripts/extract_messages.py && python scripts/compile_messages.py
Option --report : liste les chaînes non traduites par langue.
"""

import ast
import re
import sys
from pathlib import Path

import polib

ROOT = Path(__file__).resolve().parent.parent
LOCALE_DIR = ROOT / "locale"
SOURCES = [ROOT / "apps", ROOT / "config", ROOT / "templates"]

PY_FUNCTIONS = {"_", "gettext", "gettext_lazy", "gettext_noop"}
TPL_PATTERN = re.compile(r"""\{%\s*trans(?:late)?\s+(?P<q>["'])(?P<msg>.*?)(?P=q)""")
BLOCK_PATTERN = re.compile(
    r"\{%\s*blocktrans(?:late)?\b[^%]*%\}(?P<msg>.*?)\{%\s*endblocktrans(?:late)?\s*%\}", re.S
)
VAR_PATTERN = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def unescape(text: str) -> str:
    return text.replace('\\"', '"').replace("\\'", "'").replace("\\n", "\n")


def python_messages(text: str) -> list[str]:
    """Premier argument littéral des appels de traduction (concaténations implicites incluses)."""
    messages = []
    for node in ast.walk(ast.parse(text)):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
        first = node.args[0]
        literal = isinstance(first, ast.Constant) and isinstance(first.value, str)
        if name in PY_FUNCTIONS and literal:
            messages.append(first.value)
    return messages


def collect() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for base in SOURCES:
        for path in base.rglob("*"):
            if "migrations" in path.parts or "tests" in path.parts:
                continue
            if path.suffix not in {".py", ".html", ".txt"}:
                continue
            text = path.read_text(encoding="utf-8")
            if path.suffix == ".py":
                matches = python_messages(text)
            else:
                matches = [unescape(m.group("msg")) for m in TPL_PATTERN.finditer(text)]
                matches += [
                    VAR_PATTERN.sub(r"%(\1)s", m.group("msg")) for m in BLOCK_PATTERN.finditer(text)
                ]
            for msg in matches:
                if msg.strip():
                    found.setdefault(msg, set()).add(str(path.relative_to(ROOT)))
    return found


def main():
    messages = collect()
    for po_path in sorted(LOCALE_DIR.glob("*/LC_MESSAGES/django.po")):
        lang = po_path.parent.parent.name
        po = polib.pofile(str(po_path))
        known = {entry.msgid for entry in po}
        added = 0
        for msgid, files in sorted(messages.items()):
            if msgid in known:
                continue
            po.append(
                polib.POEntry(
                    msgid=msgid,
                    msgstr=msgid if lang == "fr" else "",
                    occurrences=[(f, "") for f in sorted(files)][:3],
                )
            )
            added += 1
        po.save(str(po_path))
        missing = [e.msgid for e in po if not e.msgstr]
        print(f"{lang}: +{added} chaîne(s), {len(missing)} non traduite(s)")
        if "--report" in sys.argv:
            for msgid in missing:
                print(f"   - {msgid}")


if __name__ == "__main__":
    main()
