"""Idiomas de la interfaz: español (texto fuente), inglés y chino simplificado.

Los textos se escriben en español en el código y se traducen con _("…"). Las claves con
marcadores usan nombres: _("Aplicando {style} a la barra…", style=nombre).
Si falta una traducción se muestra el español, nunca una clave vacía.
"""
from __future__ import annotations

import json
import locale
import os
from pathlib import Path

from translations import CATALOG

SUPPORTED = ("es", "en", "zh")
# Lo que se ve en el selector: cada idioma con su propio nombre.
NATIVE_NAMES = {"es": "Español", "en": "English", "zh": "简体中文"}

_current = "es"


def system_language() -> str:
    """Idioma de la interfaz de Windows: español, chino o, si no, inglés."""
    try:
        import ctypes
        primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        return {0x0A: "es", 0x04: "zh"}.get(primary, "en")
    except (AttributeError, OSError):
        pass
    code = (locale.getlocale()[0] or os.environ.get("LANG", "")).lower()
    if code.startswith(("es", "spanish")):
        return "es"
    if code.startswith(("zh", "chinese")):
        return "zh"
    return "en"


def resolve(preference: str | None) -> str:
    return preference if preference in SUPPORTED else system_language()


def set_language(preference: str | None) -> str:
    """preference: "es", "en", "zh" o "auto"/None (idioma de Windows)."""
    global _current
    _current = resolve(preference)
    return _current


def current() -> str:
    return _current


def preference_from_file(config: Path) -> str:
    try:
        return str(json.loads(config.read_text(encoding="utf-8-sig")).get("language") or "auto")
    except (OSError, ValueError, AttributeError):
        return "auto"


def translate(text: str, language: str, **values) -> str:
    if language != "es":
        entry = CATALOG.get(text)
        if entry:
            text = entry[0 if language == "en" else 1] or text
    return text.format(**values) if values else text


def _(text: str, **values) -> str:
    return translate(text, _current, **values)
