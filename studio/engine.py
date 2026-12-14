from __future__ import annotations

import copy
import ctypes
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

# PIL se importa solo donde se dibuja: el watcher no lo necesita y así ocupa menos memoria.

from i18n import _
from paths import app_executable, app_script, data_root, inside, legacy_root, resource_root, ensure_data_dirs

SIZES = (16, 20, 24, 30, 32, 36, 40, 48, 64, 96, 128, 256)
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PINS = Path(os.environ.get("APPDATA", "")) / r"Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar"
DEFAULT_CONFIG = {
    "style": "mono-dark",
    "preview_style": "mono-dark",
    "app": "",
    "autostart": True,
    "excluded": [],
    "mask_overrides": {},
    "follow_theme": False,
    "theme_styles": {"dark": "mono-dark", "light": "mono-light"},
    "tray": True,
    "palette": "",
    "palette_mode": "auto",
    "notifications": True,
}


FALLBACK_ACCENT = "#7C8CFF"
_ACCENT_CACHE: list = [0.0, None]


def windows_accent() -> str | None:
    """Color de acento de Windows como #RRGGBB (None fuera de Windows). Se cachea 3 s."""
    import time as _time
    if _time.monotonic() - _ACCENT_CACHE[0] < 3:
        return _ACCENT_CACHE[1]
    value = None
    try:
        import winreg
        for key_path, name in ((r"Software\Microsoft\Windows\DWM", "AccentColor"),
                               (r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent", "AccentColorMenu")):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                    raw = int(winreg.QueryValueEx(key, name)[0]) & 0xFFFFFFFF  # 0xAABBGGRR
                value = f"#{raw & 0xFF:02X}{(raw >> 8) & 0xFF:02X}{(raw >> 16) & 0xFF:02X}"
                break
            except OSError:
                continue
    except ImportError:
        value = None
    _ACCENT_CACHE[:] = [_time.monotonic(), value]
    return value


def windows_theme() -> str:
    """'light' o 'dark' según el tema de la barra de tareas (SystemUsesLightTheme)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return "light" if int(winreg.QueryValueEx(key, "SystemUsesLightTheme")[0]) else "dark"
    except (ImportError, OSError):
        return "dark"


def is_accent(value) -> bool:
    return str(value).strip().lower() == "accent"


def resolve_color(value: str) -> str:
    return (windows_accent() or FALLBACK_ACCENT) if is_accent(value) else str(value)


def style_colors(style: dict) -> list:
    if style.get("renderer", "mono") != "mono":
        return [value for value in (style.get("colors") or {}).values() if value]
    return [style.get("tile", {}).get("fill"), style.get("tile", {}).get("border", {}).get("color"), style.get("glyph", {}).get("color")]


def uses_accent(style: dict) -> bool:
    return any(is_accent(value) for value in style_colors(style))


def cache_key(style_id: str) -> str:
    """Nombre de la carpeta de caché. Incluye el acento si el estilo lo usa, así un cambio
    de acento en Windows genera iconos nuevos en vez de reutilizar los viejos."""
    try:
        style = get_style(style_id)
    except ValueError:
        return style_id
    if uses_accent(style):
        return f"{style_id}@{resolve_color('accent').lstrip('#').upper()}"
    return style_id


def rgba(value: str) -> tuple[int, int, int, int]:
    value = resolve_color(value).lstrip("#")
    if len(value) == 6:
        value += "FF"
    if len(value) != 8:
        raise ValueError(f"Color invalido: {value}")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4, 6))


def user_styles_dir() -> Path:
    return data_root() / "styles"


def list_styles() -> list[dict]:
    """Estilos incluidos primero y después los del usuario (data/styles). Un estilo del usuario
    con el mismo id que uno incluido no lo sustituye: se ignora para no romper el contrato."""
    styles: dict[str, dict] = {}
    for folder, builtin in ((resource_root() / "styles", True), (user_styles_dir(), False)):
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.json")):
            try:
                style = json.loads(path.read_text(encoding="utf-8-sig"))
                validate_style(style)
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if style["id"] in styles and styles[style["id"]]["_builtin"]:
                continue
            style["_path"] = str(path)
            style["_builtin"] = builtin
            if builtin:
                # Textos de los estilos incluidos en el idioma de la interfaz (los propios son del usuario).
                for key in ("name", "variant", "description", "pack_name"):
                    if isinstance(style.get(key), str):
                        style[key] = _(style[key])
            style.setdefault("pack", "mono")
            style.setdefault("pack_name", "Mono")
            style.setdefault("renderer", "mono")
            style.setdefault("variant", style.get("name", style["id"]))
            styles[style["id"]] = style
    if not styles:
        raise RuntimeError("No hay estilos empaquetados")
    pack_order = {pack: index for index, pack in enumerate(PACK_ORDER)}
    return sorted(styles.values(), key=lambda item: (pack_order.get(item["pack"], 99), not item["_builtin"],
                                                    item.get("order", 50), item["name"].lower()))


PACK_ORDER = ("mono", "retro95", "synthwave", "dotmatrix", "tela", "line", "sweet", "metro")


def list_packs() -> list[dict]:
    """Un registro por pack con su variante por defecto y sus variantes."""
    packs: dict[str, dict] = {}
    for style in list_styles():
        pack = packs.setdefault(style["pack"], {"id": style["pack"], "name": style["pack_name"], "variants": [], "default": None})
        pack["variants"].append(style)
        if pack["default"] is None or (style.get("pack_default") and not pack["default"].get("pack_default")):
            pack["default"] = style
    return list(packs.values())


def palettes_dir() -> Path:
    return resource_root() / "palettes"


def list_palettes() -> list[dict]:
    """Paletas por tema (cada una con modo oscuro y claro)."""
    result = []
    files = sorted(palettes_dir().glob("*.json"), key=lambda p: (p.stem != "omnia", p.stem)) if palettes_dir().is_dir() else []
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        for palette in data.get("palettes", []):
            if isinstance(palette.get("modes"), dict) and re.fullmatch(r"[a-z0-9-]+", str(palette.get("id", ""))):
                palette.setdefault("source", data.get("collection", ""))
                for key in ("name", "description"):
                    if isinstance(palette.get(key), str):
                        palette[key] = _(palette[key])
                result.append(palette)
    return result


def get_palette(palette_id: str) -> dict:
    for palette in list_palettes():
        if palette["id"] == palette_id:
            return palette
    raise ValueError(f"Paleta desconocida: {palette_id}")


def compose_style_id(style_id: str, palette_id: str = "", mode: str = "") -> str:
    """Id compuesto: <variante>+<paleta>.<modo>. Sin paleta es el id de la variante tal cual."""
    if not palette_id:
        return style_id
    if mode not in ("dark", "light"):
        mode = windows_theme()
    return f"{style_id}+{palette_id}.{mode}"


def split_style_id(style_id: str) -> tuple[str, str, str]:
    base, _, palette = style_id.partition("+")
    palette_id, _, mode = palette.partition(".")
    return base, palette_id, mode


def apply_palette(style: dict, colors: dict) -> dict:
    """Sustituye los colores de un estilo por los roles de una paleta (bg, fg, accent…)."""
    result = copy.deepcopy(style)
    for path, role in (style.get("palette_roles") or {}).items():
        value = "" if role == "auto" else colors.get(role)
        if value is None:
            continue
        keys = path.split(".")
        target = result if style.get("renderer", "mono") == "mono" else result.setdefault("colors", {})
        for key in keys[:-1]:
            target = target.setdefault(key, {})
        target[keys[-1]] = value
    if style.get("renderer", "mono") == "mono" and not style.get("palette_roles"):
        # Estilos propios antiguos: relleno = fondo, borde y símbolo = texto (respeta el relleno transparente)
        if len(str(result["tile"]["fill"]).lstrip("#")) != 8 or str(result["tile"]["fill"]).upper()[-2:] != "00":
            result["tile"]["fill"] = colors["bg"]
        result["tile"]["border"]["color"] = colors["fg"]
        result["glyph"]["color"] = colors["fg"]
    return result


def validate_style(style: dict) -> None:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", str(style.get("id", ""))):
        raise ValueError(_("id de estilo no válido"))
    renderer = style.get("renderer", "mono")
    if renderer != "mono":
        from renderers import RENDERERS
        if renderer not in RENDERERS or not isinstance(style.get("colors"), dict):
            raise ValueError(f"Renderizador desconocido: {renderer}")
        for value in style["colors"].values():
            text = str(value).lstrip("#")
            if value and not is_accent(value) and (len(text) not in (6, 8) or any(c not in "0123456789abcdefABCDEF" for c in text)):
                raise ValueError(_("Color no válido: {value}", value=value))
        return
    for value in style_colors(style):
        if not is_accent(value):
            text = str(value).lstrip("#")
            if len(text) not in (6, 8) or any(c not in "0123456789abcdefABCDEF" for c in text):
                raise ValueError(_("Color no válido: {value}", value=value))
    for section, key in (("tile", "margin"), ("tile", "radius"), ("glyph", "max_width"), ("glyph", "max_height")):
        float(style[section][key])
    float(style["tile"]["border"]["width"])
    float(style["canvas"]["reference_size"])


def slugify(text: str) -> str:
    import unicodedata
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:40] or "estilo"


def save_user_style(style: dict) -> dict:
    clean = {key: value for key, value in style.items() if not key.startswith("_")}
    validate_style(clean)
    builtin = {item["id"] for item in list_styles() if item.get("_builtin")}
    if clean["id"] in builtin:
        raise ValueError(_("Ese id pertenece a un estilo incluido"))
    folder = user_styles_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{clean['id']}.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)
    return get_style(clean["id"])


def unique_style_id(name: str) -> str:
    base = slugify(name)
    taken = {item["id"] for item in list_styles()}
    candidate, index = base, 2
    while candidate in taken:
        candidate, index = f"{base}-{index}", index + 1
    return candidate


def delete_user_style(style_id: str) -> None:
    path = user_styles_dir() / f"{style_id}.json"
    if not path.is_file():
        raise ValueError(_("Solo se pueden borrar estilos propios"))
    trash = data_root() / "backups" / "styles"
    trash.mkdir(parents=True, exist_ok=True)
    shutil.move(str(path), trash / f"{datetime.now():%Y%m%d-%H%M%S}-{style_id}.json")


def get_style(style_id: str) -> dict:
    base_id, palette_id, mode = split_style_id(style_id)
    style = next((item for item in list_styles() if item["id"] == base_id), None)
    if style is None:
        raise ValueError(f"Estilo desconocido: {base_id}")
    if not palette_id:
        return style
    palette = get_palette(palette_id)
    mode = mode if mode in palette["modes"] else next(iter(palette["modes"]))
    result = apply_palette(style, palette["modes"][mode])
    result["id"] = style_id
    result["name"] = f"{style['name']} · {palette['name']}"
    result["_palette"] = palette_id
    result["_palette_mode"] = mode
    result["_palette_colors"] = list(dict.fromkeys(palette["modes"][mode].values())) + ["#000000", "#FFFFFF"]
    return result


def load_apps() -> list[dict]:
    """Prioriza un escaneo del usuario; si no existe, usa el inventario empaquetado."""
    scan = data_root() / "scan" / "inventory.json"
    source = scan if scan.is_file() else resource_root() / "data" / "inventory.json"
    if not source.is_file():
        return []  # build limpio: la primera ejecución escanea las apps de este equipo
    try:
        records = json.loads(source.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return []
    if isinstance(records, dict):
        records = [records]
    apps = []
    for record in records:
        app = dict(record)
        original = Path(record.get("OriginalPng") or "")
        if not original.is_file():
            original = resource_root() / "originals" / f"{record['Id']}.png"
        app["OriginalPath"] = str(original) if original.is_file() else ""
        app["BundledIco"] = str(resource_root() / "icons" / f"{record['Id']}.ico")
        apps.append(app)
    return sorted(apps, key=lambda app: app["Name"].lower())


def run_ps(script: str, *arguments: str, timeout: int = 180) -> subprocess.CompletedProcess:
    """Solo para el escaneo de aplicaciones (Get-StartApps no tiene equivalente directo). El resto
    de operaciones con Windows van por winnative, sin PowerShell."""
    script_path = Path(script)
    full_path = script_path if script_path.is_absolute() else resource_root() / "scripts" / script
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(full_path), *map(str, arguments)],
        capture_output=True,
        encoding="utf-8-sig",
        errors="replace",
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )


def resolve_shortcut(link: Path) -> dict:
    import winnative

    return winnative.read_shortcut(Path(link))


def _path_or_none(value) -> Path | None:
    """Ruta de un campo del acceso, o None si está vacío. Ojo: Path("") es la carpeta actual, no «nada»."""
    text = os.path.expandvars(str(value or "")).strip().strip('"')
    return Path(text) if text else None


EXPLORER_NAMES = {"file explorer", "explorador de archivos", "explorador", "windows explorer", "文件资源管理器",
                  "explorateur de fichiers", "datei-explorer", "esplora file", "explorador de ficheiros"}


def is_explorer_link(info: dict) -> bool:
    """El acceso del Explorador de archivos no apunta a ningún .exe: se reconoce por su nombre en shell32 (-22579)."""
    if str(info.get("Name", "")).strip().lower() in EXPLORER_NAMES:
        return True
    try:
        raw = Path(info.get("Link") or "").read_bytes()
    except OSError:
        return False
    return "shell32.dll,-22579" in _wide_text(raw).lower()


def _own_folder(path: Path) -> bool:
    """Carpeta de Transmuta: nunca se adivina un .exe ahí (sería el propio Transmuta)."""
    try:
        own = app_executable().resolve().parent
        resolved = path.resolve()
        return resolved == own or own in resolved.parents
    except OSError:
        return False


def actual_exe(info: dict) -> Path | None:
    advertised = {
        "craft anything": "craft-anything.exe",
        "displaywidget center": "DisplayWidgetCenter.exe",
        "figcraft": "figcraft.exe",
        "photocraft": "photocraft.exe",
    }
    name = info["Name"].lower()
    working = _path_or_none(info.get("WorkingDirectory"))
    if name in advertised and working is not None:
        candidate = working / advertised[name]
        if candidate.is_file():
            return candidate
    if appsfolder_id(info):
        return None  # explorer.exe solo abre la app de la Store: su icono es el del paquete
    target = _path_or_none(info.get("Target"))
    if target is None:
        # Accesos especiales de Windows sin .exe (Explorador, Configuración…): no se adivina nada,
        # salvo el Explorador, cuyo icono es el de explorer.exe.
        if is_explorer_link(info):
            explorer = Path(os.environ.get("WINDIR", r"C:\Windows")) / "explorer.exe"
            return explorer if explorer.is_file() else None
        return None
    if target.suffix.lower() == ".exe" and target.is_file():
        return target
    if working is not None and working.is_dir() and not _own_folder(working):
        excluded = re.compile(r"(?i)(unins|uninst|setup|update|patch|cli|helper|crash|service)")
        candidates = [path for path in working.glob("*.exe") if path.is_file() and not excluded.search(path.name)]
        if candidates:
            return max(candidates, key=lambda path: path.stat().st_size)
    return target if target.is_file() else None


def extract_icon(exe: Path, destination: Path, index: int = 0) -> bool:
    import winnative

    return winnative.save_icon_png(Path(exe), Path(destination), index) and Path(destination).is_file()


def resolved_colors(style: dict) -> dict:
    """Copia del estilo con «accent» (acento de Windows) resuelto en todos los colores."""
    if style.get("renderer", "mono") == "mono" or not uses_accent(style):
        return style
    result = dict(style)
    result["colors"] = {key: resolve_color(value) if value else value for key, value in style["colors"].items()}
    return result


def render(mask: Image.Image, size: int, style: dict) -> Image.Image:
    """Compone una máscara con un estilo. Los packs distintos de Mono tienen su propio renderizador."""
    from PIL import Image, ImageDraw

    renderer = style.get("renderer", "mono")
    if renderer != "mono":
        from renderers import RENDERERS
        return RENDERERS[renderer](mask, size, resolved_colors(style))
    ss = 8 if size <= 48 else 4
    canvas_size = size * ss
    reference = float(style["canvas"]["reference_size"])
    k = canvas_size / reference
    outside = style["canvas"].get("outside", "transparent")
    background = (0, 0, 0, 0) if outside == "transparent" else rgba(outside)
    image = Image.new("RGBA", (canvas_size, canvas_size), background)
    draw = ImageDraw.Draw(image)
    tile = style["tile"]
    margin = float(tile["margin"])
    radius = float(tile["radius"])
    border = tile["border"]
    has_border = float(border["width"]) > 0
    border_width = max(float(border.get("small_size_min_px", 1)), size * float(border["width"]) / reference)
    draw.rounded_rectangle(
        (round(margin * k), round(margin * k), round((reference - margin) * k), round((reference - margin) * k)),
        radius=round(radius * k),
        fill=rgba(tile["fill"]),
        outline=rgba(border["color"]) if has_border else None,
        width=max(1, round(border_width * ss)) if has_border else 0,
    )
    glyph = style["glyph"]
    scale = min((float(glyph["max_width"]) * k) / mask.width, (float(glyph["max_height"]) * k) / mask.height)
    width, height = max(1, round(mask.width * scale)), max(1, round(mask.height * scale))
    resized = mask.resize((width, height), Image.Resampling.LANCZOS)
    if float(glyph.get("opacity", 1.0)) < 1.0:
        resized = resized.point(lambda value: round(value * float(glyph["opacity"])))
    logo = Image.new("RGBA", (width, height), rgba(glyph["color"]))
    logo.putalpha(resized)
    image.alpha_composite(logo, (round(canvas_size / 2 - width / 2), round(canvas_size / 2 - height / 2)))
    return image.resize((size, size), Image.Resampling.LANCZOS)


def validate_ico(path: Path) -> None:
    from PIL import Image

    with Image.open(path) as image:
        expected = {(size, size) for size in SIZES}
        if set(image.ico.sizes()) != expected:
            raise RuntimeError(f"Tamanos ICO incorrectos: {path}")
        top = image.ico.getimage((256, 256)).convert("RGBA")
        if top.getpixel((0, 0))[3] != 0:
            raise RuntimeError(f"Exterior no transparente: {path}")
        small = image.ico.getimage((32, 32)).convert("RGBA")
        if small.getbbox() is None:
            raise RuntimeError(f"Icono vacio: {path}")


def generate_icon(name: str, original: str, style_id: str, ico_path: Path, png_path: Path, mask_method: str = "") -> dict:
    """La carga pesada solo ocurre en el proceso de generacion o en un hilo de GUI."""
    from mask_engine import choose_mask

    style = with_tint(get_style(style_id), original, source=not mask_method)
    mask, method, metrics = choose_mask({"Name": name, "OriginalPng": original, "MaskOverride": mask_method,
                                         "PreferredMask": style.get("mask_preference", "")})
    ico_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    frames = {size: render(mask, size, style) for size in SIZES}
    frames[256].save(png_path, optimize=True)
    frames[256].save(
        ico_path,
        format="ICO",
        sizes=[(size, size) for size in SIZES],
        append_images=[frames[size] for size in SIZES if size != 256],
    )
    validate_ico(ico_path)
    return {"name": name, "style": style_id, "method": method, "metrics": metrics, "ico": str(ico_path), "png": str(png_path)}


TINTED = ("tela", "metro")


def with_tint(style: dict, original: str, tint: str | None = None, source: bool = True) -> dict:
    """Datos de la app que algunos packs necesitan: su color (Tela, Metro, sin paleta) y su
    icono original en color (Retro 95, salvo que el usuario haya elegido otra silueta)."""
    renderer = style.get("renderer")
    needs_tint = renderer in TINTED and not style.get("_palette")
    needs_source = renderer == "retro95" and source and bool(original)
    if not (needs_tint or needs_source):
        return style
    result = dict(style)
    if needs_tint:
        from renderers import app_tint
        result["_tint"] = tint or (app_tint(original, style.get("colors", {}).get("accent", "#5B6CFF")) if original else None)
    if needs_source:
        result["_source"] = original
    return result


def patch_lnk(original: Path, icon: Path, output: Path) -> None:
    from lnk_patch import patch_icon

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(patch_icon(original.read_bytes(), str(icon)))


TASKBAND_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Taskband"


def backup_taskband(path: Path) -> None:
    """Copia (informativa) del registro de anclajes de la barra, en JSON (antes se exportaba con una herramienta externa)."""
    import base64

    try:
        import winreg
    except ImportError:
        return
    values = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, TASKBAND_KEY) as key:
            index = 0
            while True:
                try:
                    name, data, kind = winreg.EnumValue(key, index)
                except OSError:
                    break
                index += 1
                if isinstance(data, bytes):
                    data = {"base64": base64.b64encode(data).decode("ascii")}
                values[name] = {"type": kind, "data": data}
    except OSError:
        return
    path.write_text(json.dumps(values, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def _same_path(first: str, second: str) -> bool:
    return os.path.normcase(os.path.expandvars(str(first or "")).strip()) == os.path.normcase(os.path.expandvars(str(second or "")).strip())


def _check_patched_link(path: Path, manifest: dict) -> None:
    """El acceso parcheado solo puede diferir del original en el icono."""
    from winnative import read_shortcut

    check = read_shortcut(path)
    if not _same_path(check["Target"], manifest["Target"]):
        original_icon = re.sub(r",\s*-?\d+$", "", str(manifest.get("OriginalIconLocation") or ""))
        advertised = _same_path(check["Target"], manifest["Icon"]) and _same_path(manifest["Target"], original_icon)
        if not advertised:
            raise RuntimeError(f"TargetPath modificado en {path}")
    for key in ("Arguments", "WorkingDirectory", "Description", "Hotkey", "WindowStyle", "AppUserModelID"):
        if key in manifest and check.get(key) != manifest[key]:
            raise RuntimeError(f"{key} modificado en {path}")
    icon_path = re.sub(r",\s*-?\d+$", "", str(check["IconLocation"] or ""))
    if not _same_path(icon_path, manifest["Icon"]):
        raise RuntimeError(f"IconLocation incorrecto: {check['IconLocation']}")


def apply_icon(link: Path, icon: Path) -> str:
    """Cambia el icono de un acceso anclado. Guarda antes una copia (original.lnk + manifest.json),
    prepara el acceso nuevo aparte, lo comprueba y solo entonces lo pone en su sitio."""
    from winnative import read_shortcut

    link, icon = Path(link), Path(icon)
    if not link.is_file():
        raise RuntimeError(f"Falta el acceso {link}")
    if not icon.is_file():
        raise RuntimeError(f"Falta el icono {icon}")
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", link.stem).strip("-") or "acceso"
    root = data_root() / "backups" / "watcher"
    backup = root / f"{datetime.now():%Y%m%d-%H%M%S}-{safe}"
    suffix = 2
    while backup.exists():
        backup = root / f"{datetime.now():%Y%m%d-%H%M%S}-{safe}-{suffix}"
        suffix += 1
    backup.mkdir(parents=True)
    raw = backup / "original.lnk"
    candidate = backup / "candidate.lnk"
    shutil.copy2(link, raw)
    backup_taskband(backup / "taskband.json")
    before = read_shortcut(link)
    manifest = {
        "Link": str(link),
        "Icon": str(icon),
        "OriginalIconLocation": before["IconLocation"],
        "Target": before["Target"],
        "Arguments": before["Arguments"],
        "WorkingDirectory": before["WorkingDirectory"],
        "Description": before["Description"],
        "Hotkey": before["Hotkey"],
        "WindowStyle": before["WindowStyle"],
        "AppUserModelID": before["AppUserModelID"],
    }
    (backup / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    patch_lnk(raw, icon, candidate)
    _check_patched_link(candidate, manifest)
    try:
        shutil.copy2(candidate, link)
        _check_patched_link(link, manifest)
    except Exception:
        shutil.copy2(raw, link)
        notify_shell()
        raise
    notify_shell(link)
    return str(backup)


def read_config() -> dict:
    """`style` es el estilo que usa el watcher; `preview_style` solo lo que se mira en la GUI."""
    ensure_data_dirs()
    path = data_root() / "config.json"
    config = copy.deepcopy(DEFAULT_CONFIG)
    if path.is_file():
        try:
            config.update(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    if not isinstance(config.get("excluded"), list):
        config["excluded"] = []
    if not isinstance(config.get("mask_overrides"), dict):
        config["mask_overrides"] = {}
    if not isinstance(config.get("theme_styles"), dict):
        config["theme_styles"] = dict(DEFAULT_CONFIG["theme_styles"])
    return config


def mask_override(name: str, config: dict | None = None) -> str:
    """Silueta de una app: la suya propia o, si no tiene, la elegida para toda la barra."""
    config = config or read_config()
    own = config.get("mask_overrides", {}).get(name)
    return str(own if own is not None else config.get("mask_default", "") or "")


def set_mask_override(name: str, method: str) -> dict:
    config = read_config()
    overrides = dict(config.get("mask_overrides", {}))
    if method or config.get("mask_default"):
        overrides[name] = method  # "" = Auto explícito (distinto de «sin elegir» si hay silueta común)
    else:
        overrides.pop(name, None)
    config["mask_overrides"] = overrides
    write_config(config)
    return config


def set_mask_for_all(method: str) -> dict:
    """Silueta común para toda la barra. Quita las elecciones por app, salvo los símbolos propios
    (SVG/PNG importados), que son de una app concreta."""
    config = read_config()
    config["mask_default"] = method
    config["mask_overrides"] = {name: value for name, value in dict(config.get("mask_overrides", {})).items()
                                if str(value).startswith("file:")}
    write_config(config)
    return config


# ---------------------------------------------------------------------- historial (Revertir)
SNAPSHOT_KEYS = ("style", "palette", "palette_mode", "follow_theme", "theme_styles", "mask_overrides", "mask_default", "excluded")
SNAPSHOT_LIMIT = 15


def history_dir() -> Path:
    return data_root() / "history"


def list_snapshots() -> list[Path]:
    """Estados guardados de la barra, del más reciente al más antiguo."""
    folder = history_dir()
    if not folder.is_dir():
        return []
    return sorted((path for path in folder.iterdir() if (path / "snapshot.json").is_file()), reverse=True)


def snapshot_info(path: Path) -> dict:
    try:
        return json.loads((path / "snapshot.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def take_snapshot(reason: str) -> Path | None:
    """Guarda cómo está la barra ahora (accesos anclados, sus iconos y el estilo) para poder volver."""
    links = pinned_links()
    config = read_config()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder = history_dir() / stamp
    try:
        (folder / "links").mkdir(parents=True)
        (folder / "icons").mkdir()
        items = []
        for index, link in enumerate(links):
            shutil.copy2(link, folder / "links" / link.name)
            icon = custom_icon(link)
            saved = ""
            if icon is not None and icon.is_file():
                saved = f"{index:03d}-{icon.name}"
                shutil.copy2(icon, folder / "icons" / saved)
            items.append({"name": link.name, "icon": str(icon) if icon else "", "saved_icon": saved})
        data = {"time": datetime.now().isoformat(timespec="seconds"), "reason": reason, "links": items,
                "config": {key: copy.deepcopy(config.get(key)) for key in SNAPSHOT_KEYS if key in config}}
        (folder / "snapshot.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        shutil.rmtree(folder, ignore_errors=True)
        return None
    for old in list_snapshots()[SNAPSHOT_LIMIT:]:
        shutil.rmtree(old, ignore_errors=True)
    return folder


def restore_snapshot(folder: Path | None = None) -> dict:
    """Vuelve al último estado guardado (o al indicado) y lo quita del historial."""
    folder = folder or next(iter(list_snapshots()), None)
    if folder is None:
        raise RuntimeError(_("No hay ningún cambio que revertir"))
    data = snapshot_info(folder)
    if not data:
        raise RuntimeError(_("No hay ningún cambio que revertir"))
    restored, missing = [], []
    for item in data.get("links", []):
        saved_link = folder / "links" / item["name"]
        current = PINS / item["name"]
        if not current.is_file():
            missing.append(Path(item["name"]).stem)  # ya no está anclado: no se vuelve a anclar
            continue
        icon = Path(item["icon"]) if item.get("icon") else None
        if icon is not None and not icon.is_file() and item.get("saved_icon"):
            icon.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(folder / "icons" / item["saved_icon"], icon)
        if saved_link.is_file() and saved_link.read_bytes() != current.read_bytes():
            shutil.copy2(saved_link, current)
            restored.append(current.stem)
    config = read_config()
    for key in SNAPSHOT_KEYS:
        if key in data.get("config", {}):
            config[key] = data["config"][key]
        elif key == "mask_default":
            config.pop(key, None)
    write_config(config)
    try:
        import watcher

        watcher._save_applied_key(cache_key(effective_style(config)))  # que el watcher no lo vuelva a cambiar
    except Exception:  # noqa: BLE001
        pass
    shutil.rmtree(folder, ignore_errors=True)
    notify_shell()
    return {"time": data.get("time", ""), "reason": data.get("reason", ""), "restored": restored, "missing": missing}


def write_config(config: dict) -> None:
    """Escritura atómica: el watcher lee este archivo cada pocos segundos."""
    ensure_data_dirs()
    path = data_root() / "config.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def effective_style(config: dict | None = None) -> str:
    """Estilo que debe usar la barra ahora: el fijo o el del tema actual si se sigue el tema."""
    config = config or read_config()
    style = config.get("style", "mono-dark")
    if config.get("follow_theme"):
        style = (config.get("theme_styles") or {}).get(windows_theme()) or style
    composite = compose_style_id(style, config.get("palette", ""), config.get("palette_mode", "auto"))
    try:
        get_style(composite)
        return composite
    except ValueError:
        try:
            get_style(style)
            return style
        except ValueError:
            return "mono-dark"


def migrate_legacy_data() -> list[str]:
    """Primera ejecución de Transmuta junto a una instalación de TaskbarMono Studio:
    copia ajustes, estilos propios, símbolos e inventario. Los iconos ya aplicados se quedan
    donde están (los anclajes apuntan a ellos) y siguen contando como transformados."""
    import sys
    if not getattr(sys, "frozen", False):
        return []
    root = data_root()
    marker = root / ".migrated"
    if marker.exists() or (root / "config.json").exists():
        return []
    old = app_executable().parent.parent / "TaskbarMonoStudio" / "data"
    copied = []
    if old.is_dir() and old.resolve() != root.resolve():
        root.mkdir(parents=True, exist_ok=True)
        for name in ("config.json", "watcher/applied-style.json"):
            source = old / name
            if source.is_file():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, root / name)
                copied.append(name)
        for folder in ("styles", "glyphs", "scan", "originals"):
            if (old / folder).is_dir():
                shutil.copytree(old / folder, root / folder, dirs_exist_ok=True)
                copied.append(folder)
    root.mkdir(parents=True, exist_ok=True)
    marker.write_text(str(old) if copied else "", encoding="utf-8")
    return copied


def update_config(**changes) -> dict:
    config = read_config()
    config.update(changes)
    write_config(config)
    return config


# ---------------------------------------------------------------------------
# Anclajes, exclusiones y restauración
# ---------------------------------------------------------------------------

def link_key(link: Path | str) -> str:
    return Path(link).name.lower()


def is_excluded(link: Path, config: dict | None = None) -> bool:
    config = config or read_config()
    return link_key(link) in {str(item).lower() for item in config.get("excluded", [])}


def set_excluded(link: Path, excluded: bool) -> dict:
    config = read_config()
    items = [item for item in config.get("excluded", []) if str(item).lower() != link_key(link)]
    if excluded:
        items.append(Path(link).name)
    config["excluded"] = sorted(items, key=str.lower)
    write_config(config)
    return config


def lnk_icon(path: Path) -> str:
    """Lee IconLocation directamente del formato Shell Link sin COM ni PowerShell."""
    data = Path(path).read_bytes()
    if len(data) < 76 or struct.unpack_from("<I", data, 0)[0] != 76:
        return ""
    flags = struct.unpack_from("<I", data, 20)[0]
    unicode = bool(flags & 0x80)
    offset = 76
    if flags & 1:
        size = struct.unpack_from("<H", data, offset)[0]
        offset += 2 + size
    if flags & 2:
        size = struct.unpack_from("<I", data, offset)[0]
        offset += size
    for name, bit in (("name", 4), ("relative", 8), ("working", 16), ("arguments", 32), ("icon", 64)):
        if flags & bit:
            count = struct.unpack_from("<H", data, offset)[0]
            offset += 2
            size = count * (2 if unicode else 1)
            raw = data[offset:offset + size]
            offset += size
            if name == "icon":
                return raw.decode("utf-16le" if unicode else "mbcs", errors="replace")
    return ""


def custom_icon(link: Path) -> Path | None:
    """Devuelve el ICO de Transmuta que usa el anclaje, o None si conserva el original."""
    try:
        icon = Path(os.path.expandvars(lnk_icon(link)))
        if icon.suffix.lower() == ".ico" and icon.is_file() and (inside(icon, data_root()) or inside(icon, legacy_root())):
            return icon
    except (OSError, struct.error, LookupError):
        pass
    return None


def pinned_links() -> list[Path]:
    return sorted(PINS.glob("*.lnk"), key=lambda path: path.name.lower()) if PINS.is_dir() else []


def is_packaged(app: dict) -> bool:
    """App empaquetada (Microsoft Store / MSIX): su identificador es «familia!app»."""
    return "!" in str(app.get("AppId") or "")


def _wide_text(raw: bytes) -> str:
    """Texto legible de datos binarios: UTF-16 en las dos alineaciones posibles (en un .lnk las
    cadenas pueden empezar en un byte impar) y bytes sueltos."""
    return "\n".join((raw.decode("utf-16le", errors="ignore"), raw[1:].decode("utf-16le", errors="ignore"),
                      raw.decode("latin-1", errors="ignore")))


def _link_text(link: Path) -> str:
    try:
        raw = Path(link).read_bytes()
    except OSError:
        return ""
    return _wide_text(raw).lower()


def pinned_links_for(app: dict) -> list[Path]:
    shortcuts = app.get("Shortcuts") or []
    if isinstance(shortcuts, str):  # ConvertTo-Json puede aplanar listas de un elemento
        shortcuts = [shortcuts]
    links = [Path(path) for path in shortcuts if Path(path).parent == PINS and Path(path).is_file()]
    if not links and is_packaged(app):
        # Acceso creado para anclar una app de la Store: lleva su identificador (en los argumentos
        # «shell:AppsFolder\…» y como AppUserModelID).
        aumid = str(app["AppId"]).lower()
        links = [link for link in pinned_links() if aumid in _link_text(link)]
    if not links:
        candidate = PINS / f"{app['Name']}.lnk"
        if candidate.is_file():
            links = [candidate]
    return links


def taskband_text() -> str:
    """Texto del registro de anclajes de la barra (Taskband\\Favorites), en minúsculas.

    Windows no crea un archivo .lnk para las apps de la Store ancladas: solo las apunta ahí,
    así que su icono sale del paquete y no se puede cambiar sin un acceso propio."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Taskband") as key:
            raw = winreg.QueryValueEx(key, "Favorites")[0]
    except (OSError, ImportError):
        return ""
    return _wide_text(bytes(raw)).lower()


def store_pinned(app: dict, text: str) -> bool:
    """True si la app de la Store está anclada «a la manera de la Store» (sin .lnk propio)."""
    if not is_packaged(app) or not text:
        return False
    if (PINS / f"{app['Name']}.lnk").is_file():
        return False
    # Windows lo apunta por su identificador («Claude_pzs8sxrjxfjjc!Claude») o, a veces, por «Nombre.lnk»
    if str(app["AppId"]).lower() in text:
        return True
    name = re.escape(f"{app['Name']}.lnk".lower())
    return re.search(rf"(?<![a-z0-9_.-]){name}", text) is not None


def appsfolder_id(info: dict) -> str:
    """Identificador de app de la Store si el acceso la abre: «Transmuta.exe --open-app <id>» (los que
    crea Transmuta) o «explorer.exe shell:AppsFolder\\<id>» (los de la 0.5.2/0.5.3 o hechos a mano)."""
    arguments = str(info.get("Arguments") or "")
    match = re.search(r"--open-app\s+\"?([\w.\-]+![\w.\-]+)", arguments)
    if match:
        return match.group(1)
    match = re.search(r"shell:appsfolder\\([^\s\"]+)", arguments, re.I)
    if match and re.split(r"[\\/]", str(info.get("Target") or ""))[-1].lower() == "explorer.exe":
        return match.group(1)
    return ""


def store_launch_command(app_id: str) -> tuple[str, str]:
    """Programa y argumentos del acceso de una app de la Store. No puede ser explorer.exe con
    «shell:AppsFolder\\…»: Windows 11 lo reconoce como la app de la Store y ancla el paquete (con su
    icono) en lugar del acceso. Con Transmuta como lanzador el anclaje es un acceso normal."""
    if getattr(sys, "frozen", False):
        return str(app_executable()), f"--open-app {app_id}"
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return str(pythonw if pythonw.is_file() else Path(sys.executable)), f'"{app_script()}" --open-app {app_id}'


def store_pin_id(app_id: str) -> str:
    """AppUserModelID del acceso: el de la propia app. Así Windows agrupa la ventana de la app abierta
    bajo este anclaje (con su icono) en lugar de mostrar un botón aparte. Como el acceso abre
    Transmuta.exe (no explorer.exe), Windows no lo cambia por el anclaje de la Store al anclarlo.
    Transmuta fija su propia identidad (setup_support.APP_USER_MODEL_ID) para no entrar en ese grupo."""
    return app_id


def create_store_shortcut(link: Path, app_id: str, icon: Path, description: str) -> Path:
    """Acceso normal que abre una app de la Store con el icono de Transmuta."""
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.exists():
        link.unlink()  # se rehace entero (p. ej. uno de la 0.5.2, que llevaba el identificador de la app)
    import winnative

    if not Path(icon).is_file():
        raise RuntimeError(f"Falta el icono {icon}")
    target, arguments = store_launch_command(app_id)
    return winnative.write_shortcut(link, target, arguments, icon=(str(icon), 0), description=description,
                                    app_id=store_pin_id(app_id))


# ---------------------------------------------------------------------- escaneo, watcher e inicio
def scan_inventory(output: Path) -> list[dict]:
    """Escanea las apps del equipo. PowerShell solo lista (Get-StartApps, registro, bibliotecas de
    juegos); los iconos se extraen aquí, sin compilar nada."""
    output = Path(output)
    result = run_ps("inventory_installed_apps.ps1", "-OutRoot", str(output), timeout=300)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    inventory = output / "inventory.json"
    records = json.loads(inventory.read_text(encoding="utf-8-sig"))
    if isinstance(records, dict):
        records = [records]
    for record in records:
        png = Path(record.get("OriginalPng") or output / "originals" / f"{record['Id']}.png")
        status = "NO_ICON"
        for attempt in record.pop("IconTries", None) or []:
            path, _sep, index = str(attempt).rpartition("|")
            if not path:
                path, index = str(attempt), "0"
            try:
                if extract_icon(Path(path), png, int(index or 0)):
                    status = "OK"
                    break
            except (OSError, ValueError, RuntimeError):
                continue
        record["IconStatus"] = status
        record["OriginalPng"] = str(png) if status == "OK" else ""
    inventory.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    return load_apps()


def watcher_status() -> dict:
    try:
        return json.loads((data_root() / "watcher" / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _is_transmuta_process(path: Path | None) -> bool:
    if path is None:
        return False
    name = path.name.lower()
    if name in ("python.exe", "pythonw.exe"):
        return True  # desde el código fuente
    try:
        return path.resolve() == app_executable().resolve() or name == "transmuta.exe"
    except OSError:
        return False


def stop_watcher(wait: float = 6.0) -> str:
    """Pide al watcher que pare (stop.flag; quita su icono de la bandeja). Si no responde, lo cierra,
    pero solo si el proceso es de verdad Transmuta."""
    import time
    import winnative

    pid = int(watcher_status().get("pid") or 0)
    if not pid or not winnative.is_running(pid):
        return "not-running"
    flag = data_root() / "watcher" / "stop.flag"
    flag.parent.mkdir(parents=True, exist_ok=True)
    flag.write_text("stop", encoding="utf-8")
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(0.2)
        if not winnative.is_running(pid):
            return "stopped"
    if not _is_transmuta_process(winnative.process_path(pid)):
        raise RuntimeError(_("No se pudo detener el watcher"))
    winnative.terminate(pid)
    return "terminated"


def startup_dir() -> Path:
    return Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup"


def install_startup(executable: Path | None = None) -> Path:
    """Acceso en la carpeta Inicio que arranca el watcher (minimizado, sin ventana)."""
    import setup_support

    folder = startup_dir()
    keep = data_root() / "startup-backup"
    old = folder / "TaskbarMono Watcher.lnk"  # versiones anteriores: no lanzar dos watchers
    if old.is_file():
        keep.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old), str(keep / old.name))
    link = setup_support.startup_link()
    if link.is_file():
        keep.mkdir(parents=True, exist_ok=True)
        shutil.copy2(link, keep / "Transmuta Watcher.previous.lnk")
    setup_support.create_shortcut(link, Path(executable or app_executable()), "--watch",
                                  _("Transmuta: aplica el pack elegido a los nuevos anclajes"), minimized=True)
    return link


def disable_startup() -> list[str]:
    disabled = data_root() / "disabled"
    moved = []
    for name in ("Transmuta Watcher.lnk", "TaskbarMono Watcher.lnk"):
        link = startup_dir() / name
        if link.is_file():
            disabled.mkdir(parents=True, exist_ok=True)
            shutil.move(str(link), str(disabled / name))
            moved.append(name)
    return moved


def _backup_dirs() -> list[Path]:
    roots = []
    candidates = [data_root() / "backups" / "watcher", legacy_root() / "backups" / "watcher",
                  legacy_root() / "studio_data" / "backups" / "watcher"]
    # Copias hechas por otras builds (dist\TaskbarMonoStudio\data, dist\Transmuta\data…)
    candidates += sorted((legacy_root() / "dist").glob("*/data/backups/watcher"))
    for root in candidates:
        if root.is_dir() and root.resolve() not in [item.resolve() for item in roots]:
            roots.append(root)
    return roots


def find_backups(link: Path) -> list[dict]:
    """Backups con manifest del anclaje, ordenados del más antiguo al más reciente."""
    target = str(link).lower()
    found = []
    for root in _backup_dirs():
        for manifest in root.glob("*/manifest.json"):
            try:
                data = json.loads(manifest.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if str(data.get("Link", "")).lower() != target or not (manifest.parent / "original.lnk").is_file():
                continue
            data["_dir"] = manifest.parent
            found.append(data)
    # El primer campo del nombre es yyyymmdd-HHMMSS, así que el orden por nombre es cronológico.
    return sorted(found, key=lambda item: item["_dir"].name)


def _is_studio_icon(location: str) -> bool:
    location = re.sub(r",\s*-?\d+$", "", location or "").strip()
    if not location:
        return False
    path = Path(os.path.expandvars(location))
    return inside(path, data_root()) or inside(path, legacy_root())


def original_backup(link: Path) -> Path | None:
    """Busca el LNK previo a cualquier icono de Transmuta (o TaskbarMono), no solo el último backup."""
    for backup in find_backups(link):
        if not _is_studio_icon(str(backup.get("OriginalIconLocation", ""))):
            return backup["_dir"] / "original.lnk"
    # Copias completas de la barra hechas por la primera versión (backups/<fecha>/TaskBar).
    legacy = sorted((legacy_root() / "backups").glob(f"*/TaskBar/{link.name}"))
    for candidate in legacy:
        if candidate.is_file() and custom_icon(candidate) is None:
            return candidate
    return None


def notify_shell(link: Path | None = None) -> None:
    try:
        shell32 = ctypes.windll.shell32
        if link is not None:
            shell32.SHChangeNotify(0x00002000, 0x0005, ctypes.c_wchar_p(str(link)), None)
        shell32.SHChangeNotify(0x08000000, 0, None, None)
    except (AttributeError, OSError):
        pass


def restore_original(link: Path) -> Path:
    """Restaura el LNK original. Guarda antes una copia del estado actual."""
    source = original_backup(link)
    if source is None:
        raise RuntimeError(_("No hay una copia del acceso original para este anclaje"))
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safety = data_root() / "backups" / "restore" / f"{stamp}-{link.stem}.lnk"
    safety.parent.mkdir(parents=True, exist_ok=True)
    if link.is_file():
        shutil.copy2(link, safety)
    shutil.copy2(source, link)
    notify_shell(link)
    return source


def refresh_icon_cache() -> None:
    """Pide a Explorer que vuelva a leer iconos sin reiniciarlo."""
    subprocess.run(["ie4uinit.exe", "-show"], capture_output=True, timeout=30, creationflags=CREATE_NO_WINDOW)
    notify_shell()
