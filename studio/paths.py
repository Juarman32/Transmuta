from __future__ import annotations

import os
from pathlib import Path
import sys


def resource_root() -> Path:
    """Localiza los recursos de solo lectura tanto en desarrollo como congelado."""
    frozen = getattr(sys, "_MEIPASS", None)
    return Path(frozen) if frozen else Path(__file__).resolve().parent


def app_executable() -> Path:
    return Path(sys.executable).resolve()


def app_script() -> Path | None:
    """El script solo existe en desarrollo; en el ejecutable se invoca el propio binario."""
    if getattr(sys, "frozen", False):
        return None
    return Path(__file__).resolve().parent / "app.py"


_DATA_ROOT: Path | None = None


def data_root() -> Path:
    """Carpeta de datos. Se decide UNA vez por proceso: si cambiara a mitad (p. ej. porque la
    prueba de escritura falla un instante por el antivirus), el watcher leería otra carpeta."""
    global _DATA_ROOT
    override = os.environ.get("TRANSMUTA_DATA") or os.environ.get("TASKBAR_MONO_STUDIO_DATA")
    if override:
        return Path(override).expanduser().resolve()
    if _DATA_ROOT is None:
        _DATA_ROOT = _resolve_data_root()
    return _DATA_ROOT


def _resolve_data_root() -> Path:
    if not getattr(sys, "frozen", False):
        return resource_root().parent / "studio_data"
    candidate = app_executable().parent / "data"
    # Portable: hay un portable.flag (o ya existe data\) junto al exe. Instalado o exe único:
    # los datos van a %LOCALAPPDATA%\Transmuta y la carpeta del programa queda limpia.
    portable = (app_executable().parent / "portable.flag").exists() or candidate.is_dir()
    if not portable:
        return Path(os.environ["LOCALAPPDATA"]) / "Transmuta"
    for _attempt in range(3):
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / f".write-test-{os.getpid()}"
            probe.write_bytes(b"")
            try:
                probe.unlink()
            except OSError:
                pass  # escribir ha funcionado; un bloqueo momentáneo al borrar no cuenta
            return candidate
        except OSError:
            import time
            time.sleep(0.3)
    return Path(os.environ["LOCALAPPDATA"]) / "Transmuta"


def legacy_root() -> Path:
    """Solo activa compatibilidad legacy si el entorno o la estructura la confirman."""
    override = os.environ.get("TRANSMUTA_LEGACY_ROOT") or os.environ.get("TASKBAR_MONO_LEGACY_ROOT")
    if override:
        return Path(override)
    resources = resource_root()
    # dist\<App>\_internal: vale para Transmuta y para el antiguo TaskbarMonoStudio
    if resources.name == "_internal" and resources.parent.parent.name == "dist":
        return resources.parent.parent.parent
    if not getattr(sys, "frozen", False):
        return resources.parent
    return data_root()


def ensure_data_dirs() -> None:
    root = data_root()
    for name in ("cache", "exports", "previews", "originals", "backups", "logs", "watcher", "scan"):
        (root / name).mkdir(parents=True, exist_ok=True)


def inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except (ValueError, OSError):
        return False
