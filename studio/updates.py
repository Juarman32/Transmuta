"""Actualizaciones: de momento es un hueco preparado (placeholder).

Para activarlo:
1. Pon en RELEASES_URL la página de releases del repositorio (p. ej. https://github.com/<usuario>/Transmuta/releases).
   Con solo eso, el botón «Buscar actualizaciones» abre esa página en el navegador.
2. Para comprobarlo sin abrir el navegador, implementa latest_version(): por ejemplo, pedir
   https://api.github.com/repos/<usuario>/Transmuta/releases/latest y devolver su "tag_name" sin la «v».
   La interfaz ya sabe comparar versiones y avisar.
"""
from __future__ import annotations

RELEASES_URL = ""  # TODO: URL de releases cuando el repositorio sea público


def latest_version() -> str | None:
    """Versión más reciente publicada, o None si no se sabe (todavía sin implementar)."""
    return None  # TODO: consultar la API de releases


def is_newer(candidate: str, current: str) -> bool:
    def parts(version: str) -> tuple[int, ...]:
        numbers = []
        for piece in version.lstrip("vV").split("."):
            digits = "".join(c for c in piece if c.isdigit())
            numbers.append(int(digits or 0))
        return tuple(numbers)

    return parts(candidate) > parts(current)
