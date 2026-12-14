from __future__ import annotations

import ctypes
import atexit
import threading
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import shutil
from datetime import datetime, timezone

import i18n
from i18n import _
from paths import app_executable, app_script, data_root, ensure_data_dirs
from engine import (
    PINS, _path_or_none, actual_exe, appsfolder_id, apply_icon, cache_key, custom_icon, effective_style, extract_icon, get_style, is_excluded, load_apps,
    mask_override, read_config, resolve_shortcut, update_config,
)
from paths import inside

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def cli_command(*arguments: str) -> list[str]:
    if getattr(sys, "frozen", False):
        return [str(app_executable()), *arguments]
    return [sys.executable, str(app_script()), *arguments]


def log(event: str, **fields) -> None:
    root = data_root() / "watcher"
    root.mkdir(parents=True, exist_ok=True)
    record = {"time": datetime.now(timezone.utc).isoformat(), "event": event, **fields}
    with (root / "watcher.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def is_custom(link: Path) -> bool:
    return custom_icon(link) is not None


def safe_name(name: str) -> str:
    return "".join(character if character.isalnum() or character in "._-" else "-" for character in name).strip("-") or "App"


_SKIPPED: set = set()


class NoReliableIcon(RuntimeError):
    """No se sabe qué icono tiene la app: mejor dejar el acceso como está que inventar uno."""


def is_own_exe(path: Path | None) -> bool:
    """True si la ruta es el propio Transmuta (o algo dentro de su carpeta)."""
    if path is None:
        return False
    try:
        own = app_executable().resolve()
        return Path(path).resolve() == own or inside(Path(path), own.parent)
    except OSError:
        return False


def icon_location_source(info: dict) -> tuple[Path, int] | None:
    """Icono que el acceso ya tenía (p. ej. uno hecho a mano), si no es de Transmuta."""
    location = str(info.get("IconLocation") or "").strip()
    if not location:
        return None
    path_text, _sep, index_text = location.rpartition(",")
    if not path_text or not index_text.strip().lstrip("-").isdigit():
        path_text, index_text = location, "0"
    path = Path(os.path.expandvars(path_text.strip().strip('"')))
    if not path.is_file() or inside(path, data_root()) or is_own_exe(path):
        return None
    return path, int(index_text.strip())


def _source_marker(original: Path) -> Path:
    return original.with_suffix(".source.txt")


def forget_generated(stem: str) -> None:
    """Borra un original extraído y los iconos generados a partir de él (en todos los estilos)."""
    for path in (data_root() / "originals" / f"{stem}.png", data_root() / "originals" / f"{stem}.source.txt"):
        try:
            path.unlink()
        except OSError:
            pass
    for folder in (data_root() / "cache").glob("*"):
        for path in list(folder.glob(f"{stem}.*")) + list(folder.glob(f"{stem}--*.*")):
            try:
                path.unlink()
            except OSError:
                pass


def heal_originals() -> list[str]:
    """Las versiones anteriores extraían originales sin anotar de dónde salían (y una podía tomar el
    icono del propio Transmuta). Se descartan, junto con lo generado a partir de ellos: el watcher
    vuelve a extraerlos bien en cuanto ve el acceso sin su icono."""
    healed = []
    for png in sorted((data_root() / "originals").glob("*.png")):
        if not _source_marker(png).is_file():
            forget_generated(png.stem)
            healed.append(png.stem)
    if healed:
        log("healed_originals", items=healed)
    return healed


def extract_original(info: dict, exe: Path | None, original: Path) -> None:
    """Extrae el icono original de un acceso sin app en el inventario. Recuerda de dónde salió:
    si la fuente cambia (o es de una versión anterior, sin marca), se vuelve a extraer y se
    descartan los iconos generados con la fuente anterior."""
    if exe is not None and is_own_exe(exe):
        exe = None
    location = icon_location_source(info) if exe is None else None
    if exe is None and location is None:
        raise NoReliableIcon(_("No se reconoce el icono original de «{name}»: se deja como está", name=info["Name"]))
    source = str(exe) if exe is not None else f"{location[0]},{location[1]}"
    marker = _source_marker(original)
    try:
        previous = marker.read_text(encoding="utf-8").strip()
    except OSError:
        previous = None
    if previous == source and original.is_file():
        return
    forget_generated(original.stem)
    if exe is not None:
        ok = extract_icon(exe, original)
    elif location[0].suffix.lower() == ".ico":
        ok = _ico_to_png(location[0], original)
    else:
        ok = extract_icon(location[0], original, location[1])
    if ok:
        marker.write_text(source, encoding="utf-8")


def _ico_to_png(icon: Path, png: Path) -> bool:
    from PIL import Image

    try:
        with Image.open(icon) as image:
            sizes = image.info.get("sizes") or {image.size}
            image.size = max(sizes)
            png.parent.mkdir(parents=True, exist_ok=True)
            image.convert("RGBA").save(png)
        return True
    except (OSError, ValueError):
        return False


def generate_for_link(info: dict, apps: list[dict], style: str) -> tuple[Path, str]:
    name = info["Name"]
    exe = actual_exe(info)
    target = _path_or_none(info.get("Target"))
    if is_own_exe(exe) and not (target is not None and is_own_exe(target)):
        exe = None  # nunca usar el icono de Transmuta para otra app (solo si el acceso es del propio Transmuta)
    app = None
    store_id = appsfolder_id(info).lower()
    if store_id:
        # Acceso que abre una app de la Store: su icono es el del paquete (logo del inventario)
        app = next((candidate for candidate in apps if str(candidate.get("AppId") or "").lower() == store_id), None)
        if app is None or not app.get("OriginalPath") or not Path(app["OriginalPath"]).is_file():
            raise NoReliableIcon(_("No se reconoce el icono original de «{name}»: se deja como está", name=name))
    if exe and app is None:
        app = next((candidate for candidate in apps if str(candidate.get("Exe") or "").lower() == str(exe).lower()), None)
    if app is None:
        app = next((candidate for candidate in apps if candidate["Name"].lower() == name.lower()), None)
    original = Path(app["OriginalPath"]) if app and app.get("OriginalPath") else None
    if original is None or not original.is_file():
        original = data_root() / "originals" / f"{safe_name(name)}.png"
        extract_original(info, exe, original)
    original_text = str(original) if original.is_file() else ""
    override = mask_override(app["Name"] if app else name)
    stem = safe_name(name) + (f"--{safe_name(override)}" if override else "")
    folder = data_root() / "cache" / cache_key(style)
    ico = folder / f"{stem}.ico"
    png = folder / f"{stem}.png"
    bundled = Path(app["BundledIco"]) if app and app.get("BundledIco") else None
    if style == "mono-dark" and not override and bundled and bundled.is_file() and not ico.is_file():
        ico.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bundled, ico)
    if not ico.is_file():
        arguments = ["--generate", "--name", name, "--original", original_text, "--style", style, "--ico", str(ico), "--png", str(png)]
        if override:
            arguments += ["--mask", override]
        result = subprocess.run(
            cli_command(*arguments),
            capture_output=True,
            encoding="utf-8-sig",
            errors="replace",
            timeout=180,
            creationflags=CREATE_NO_WINDOW,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return ico, str(exe) if exe else ""


def process_link(link: Path, apps: list[dict], style: str | None = None) -> dict:
    info = resolve_shortcut(link)
    style = style or effective_style()
    icon, exe = generate_for_link(info, apps, style)
    backup = apply_icon(link, icon)
    log("applied", name=info["Name"], exe=exe, icon=str(icon), style=style, backup=backup)
    return {"name": info["Name"], "icon": str(icon), "backup": backup}


class RestyleBusy(RuntimeError):
    pass


class restyle_lock:
    """Evita que la GUI y el watcher cambien los mismos accesos a la vez."""

    def __init__(self):
        self.path = data_root() / "watcher" / "restyle.lock"
        self.handle = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if self.path.is_file() and time.time() - self.path.stat().st_mtime > 900:
                self.path.unlink()  # bloqueo huérfano de un proceso que murió
        except OSError:
            pass
        try:
            self.handle = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise RestyleBusy(_("Ya se está aplicando un estilo a la barra; inténtalo en unos segundos")) from None
        os.write(self.handle, str(os.getpid()).encode())
        return self

    def __exit__(self, *_exc):
        if self.handle is not None:
            os.close(self.handle)
            try:
                self.path.unlink()
            except OSError:
                pass


def restyle_all(style: str, progress=None, force: bool = False) -> dict:
    """Aplica un estilo a todos los anclajes no excluidos. `progress(i, total, nombre)` es opcional.
    Con `force` se rehacen también los que ya tienen ese estilo (p. ej. si cambió la silueta)."""
    ensure_data_dirs()
    with restyle_lock():
        heal_originals()
        return _restyle_all(style, progress, force)


def _restyle_all(style: str, progress=None, force: bool = False) -> dict:
    apps = load_apps()
    config = read_config()
    key = cache_key(style)
    links = [link for link in sorted(PINS.glob("*.lnk")) if not is_excluded(link, config)]
    done, errors, changed, skipped = [], [], [], []
    for index, link in enumerate(links, 1):
        if progress:
            progress(index, len(links), link.stem)
        current = custom_icon(link)
        if not force and current is not None and current.parent.name == key and current.parent.parent.name == "cache":
            done.append(link.stem)
            continue
        try:
            process_link(link, apps, style)
            done.append(link.stem)
            changed.append(link.stem)
        except NoReliableIcon as exc:
            skipped.append(link.stem)
            log("skipped", link=str(link), reason=str(exc)[:300])
        except Exception as exc:
            errors.append(f"{link.stem}: {str(exc)[:300]}")
            log("error", link=str(link), error=str(exc)[:1500])
    log("restyle_all", style=style, key=key, applied=len(done), changed=len(changed), errors=len(errors))
    _save_applied_key(key)
    return {"style": style, "applied": done, "changed": changed, "errors": errors, "skipped": skipped, "total": len(links)}


def _applied_key_path() -> Path:
    return data_root() / "watcher" / "applied-style.json"


def _load_applied_key() -> str | None:
    try:
        return json.loads(_applied_key_path().read_text(encoding="utf-8")).get("key")
    except (OSError, ValueError):
        return None


def _save_applied_key(key: str) -> None:
    path = _applied_key_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"key": key, "time": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")


def _memory_mb() -> float | None:
    """Memoria del watcher (conjunto de trabajo, MB) para mostrarla en la ventana."""
    try:
        import winnative

        return winnative.memory_mb()
    except Exception:  # noqa: BLE001
        return None


def scan(stable: bool, pending: dict, failed: dict, apps: list[dict], tray=None, paused: bool = False) -> None:
    links = sorted(PINS.glob("*.lnk"))
    current = set(links)
    for mapping in (pending, failed):
        for old in list(mapping):
            if old not in current:
                mapping.pop(old, None)
    custom = 0
    excluded = 0
    config = read_config()
    i18n.set_language(config.get("language"))  # el idioma puede cambiar desde la app sin reiniciar el watcher
    style = effective_style(config)
    applied, errored = [], []
    for link in links:
        if is_excluded(link, config):
            excluded += 1
            pending.pop(link, None)
            failed.pop(link, None)
            continue
        if is_custom(link):
            custom += 1
            pending.pop(link, None)
            failed.pop(link, None)
            continue
        try:
            stat = link.stat()
            fingerprint = (stat.st_size, stat.st_mtime_ns)
        except FileNotFoundError:
            continue
        if stable:
            if pending.get(link, (None, 0))[0] != fingerprint:
                pending[link] = (fingerprint, 1)
                continue
            count = pending[link][1] + 1
            pending[link] = (fingerprint, count)
            if count < 2:
                continue
        if failed.get(link) == fingerprint or paused:
            continue
        try:
            applied.append(process_link(link, apps, style)["name"])
            custom += 1
            pending.pop(link, None)
            failed.pop(link, None)
            _SKIPPED.discard(link)
        except NoReliableIcon as exc:
            failed[link] = fingerprint  # no se reintenta hasta que el acceso cambie
            _SKIPPED.add(link)
            log("skipped", link=str(link), reason=str(exc)[:300])
        except Exception as exc:
            failed[link] = fingerprint
            errored.append(link.stem)
            log("error", link=str(link), error=str(exc)[:1500])
    if tray is not None:
        if applied:
            tray.notify(_("Icono aplicado") if len(applied) == 1 else _("{count} iconos aplicados", count=len(applied)),
                        ", ".join(applied[:4]))
        if errored:
            tray.notify(_("No se pudo aplicar el icono"), ", ".join(errored[:4]) + " · " + _("revisa el registro en Transmuta"))
    root = data_root() / "watcher"
    root.mkdir(parents=True, exist_ok=True)
    status = json.dumps({
        "pid": os.getpid(),
        "last_scan": datetime.now(timezone.utc).isoformat(),
        "pinned_links": len(links),
        "custom_links": custom,
        "excluded_links": excluded,
        "pending": len(pending),
        "failures": len([link for link in failed if link not in _SKIPPED]),
        "skipped": len([link for link in failed if link in _SKIPPED]),
        "style": style,
        "paused": paused,
        "executable": str(app_executable()),
        "memory_mb": _memory_mb(),
    }, ensure_ascii=False, indent=2)
    # Escritura atómica: la GUI lee este archivo cada pocos segundos.
    temporary = root / "status.tmp"
    temporary.write_text(status, encoding="utf-8")
    for attempt in range(5):
        try:
            os.replace(temporary, root / "status.json")
            break
        except PermissionError:  # la ventana lo está leyendo justo ahora: se reintenta enseguida
            time.sleep(0.1 * (attempt + 1))
    if tray is not None:
        state = _("en pausa") if paused else _("{custom}/{total} iconos", custom=custom, total=len(links))
        tray.set_tooltip(f"Transmuta · {state}")


_MUTEX_HANDLE = None


def single_instance() -> bool:
    global _MUTEX_HANDLE
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_mutex = kernel32.CreateMutexW
    create_mutex.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    create_mutex.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = create_mutex(None, False, "Local\\TransmutaWatcher")
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return False
    _MUTEX_HANDLE = handle
    return True


def close_mutex() -> None:
    global _MUTEX_HANDLE
    if _MUTEX_HANDLE:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(_MUTEX_HANDLE))
        _MUTEX_HANDLE = None


atexit.register(close_mutex)


def _inventory_stamp() -> float:
    try:
        return (data_root() / "scan" / "inventory.json").stat().st_mtime
    except OSError:
        return 0.0


def stop_flag() -> Path:
    return data_root() / "watcher" / "stop.flag"


def sync_style(tray=None) -> None:
    """Sigue el tema de Windows y el color de acento: si cambia la clave de estilo, reaplica."""
    config = read_config()
    style = effective_style(config)
    if config.get("follow_theme") and style != config.get("style"):
        config = update_config(style=style)
        log("theme_changed", style=style)
    key = cache_key(style)
    saved = _load_applied_key()
    if saved is None:
        _save_applied_key(key)
        return
    if saved == key:
        return
    try:
        result = restyle_all(style)
    except RestyleBusy:
        return  # la GUI está aplicando; se reintenta en la siguiente vuelta
    if tray is not None and result["changed"]:
        try:
            name = get_style(style)["name"]
        except ValueError:
            name = style
        tray.notify(_("Estilo de la barra actualizado"), _("{style} · {count} iconos", style=name, count=len(result["changed"])))


def run(once: bool = False) -> None:
    from engine import migrate_legacy_data
    migrated = migrate_legacy_data()
    ensure_data_dirs()
    if migrated:
        log("migrated", items=migrated)
    if not once and not single_instance():
        return
    heal_originals()
    apps = load_apps()
    pending, failed = {}, {}
    log("started", mode="once" if once else "watch", pid=os.getpid(), apps=len(apps), executable=str(app_executable()))
    if once:
        scan(False, pending, failed, apps)
        return
    flag = stop_flag()  # ruta fija para todo el proceso
    try:
        flag.unlink()
    except OSError:
        pass
    stop = threading.Event()
    tray = None
    if read_config().get("tray", True):
        try:
            from tray import Tray
            tray = Tray(stop, cli_command)
            tray.start()
        except Exception as exc:  # la bandeja es opcional: el watcher sigue sin ella
            log("tray_error", error=str(exc)[:500])
            tray = None
    inventory_stamp = _inventory_stamp()
    last_sync = 0.0
    try:
        while not stop.is_set():
            try:
                if flag.exists():
                    log("stop_requested")
                    break
                stamp = _inventory_stamp()
                if stamp != inventory_stamp:
                    apps, inventory_stamp = load_apps(), stamp
                    log("inventory_reloaded", apps=len(apps))
                paused = bool(tray and tray.paused)
                if not paused and time.monotonic() - last_sync > 6:
                    sync_style(tray)
                    last_sync = time.monotonic()
                scan(True, pending, failed, apps, tray=tray, paused=paused)
                stop.wait(2)
            except Exception as exc:
                log("watch_error", error=str(exc)[:1500])
                stop.wait(10)
    finally:
        if tray is not None:
            tray.close()
        try:
            flag.unlink()
        except OSError:
            pass
        log("stopped", pid=os.getpid())
