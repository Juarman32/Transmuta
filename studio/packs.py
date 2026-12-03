"""Packs de Transmuta: un zip con la receta (estilos propios, siluetas elegidas, símbolos propios,
tema) y los iconos ya generados para verlos o usarlos fuera de la app.

Estructura:
    manifest.json
    styles/<id>.json        estilos propios
    glyphs/<archivo>        símbolos importados (SVG/PNG…)
    icons/<estilo>/<App>.ico y .png
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

from engine import generate_icon, get_style, list_styles, read_config, save_user_style, user_styles_dir, write_config
from mask_engine import GLYPH_EXTENSIONS, glyph_path, glyphs_dir

FORMAT = "transmuta-pack"
FORMATS = (FORMAT, "taskbarmono-pack")  # se aceptan packs de la versión anterior
MAX_MEMBER = 20 * 1024 * 1024
MAX_TOTAL = 200 * 1024 * 1024


def _safe(name: str) -> str:
    return "".join(c if c.isalnum() or c in "._-" else "-" for c in name).strip("-") or "App"


def export_pack(destination: Path, apps: list[dict], style_id: str, version: str = "", progress=None) -> dict:
    """`apps`: aplicaciones cuyos iconos se incluyen (normalmente las ancladas)."""
    config = read_config()
    overrides = dict(config.get("mask_overrides", {}))
    user_styles = [style for style in list_styles() if not style.get("_builtin")]
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".tmp")
    icons = 0
    with tempfile.TemporaryDirectory() as scratch, zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
        for style in user_styles:
            clean = {k: v for k, v in style.items() if not k.startswith("_")}
            archive.writestr(f"styles/{style['id']}.json", json.dumps(clean, ensure_ascii=False, indent=2))
        glyphs = []
        for override in overrides.values():
            path = glyph_path(str(override))
            if path is not None and path.is_file():
                archive.write(path, f"glyphs/{path.name}")
                glyphs.append(path.name)
        for index, app in enumerate(apps, 1):
            if progress:
                progress(index, len(apps), app["Name"])
            stem = _safe(app["Name"])
            ico, png = Path(scratch) / f"{stem}.ico", Path(scratch) / f"{stem}.png"
            try:
                generate_icon(app["Name"], app.get("OriginalPath", ""), style_id, ico, png, overrides.get(app["Name"], ""))
            except Exception:
                continue
            archive.write(ico, f"icons/{style_id}/{stem}.ico")
            archive.write(png, f"icons/{style_id}/{stem}.png")
            icons += 1
        manifest = {
            "format": FORMAT,
            "version": 1,
            "app_version": version,
            "created": datetime.now(timezone.utc).isoformat(),
            "style": style_id,
            "style_name": get_style(style_id)["name"],
            "follow_theme": bool(config.get("follow_theme")),
            "theme_styles": config.get("theme_styles", {}),
            "mask_overrides": overrides,
            "styles": [style["id"] for style in user_styles],
            "glyphs": glyphs,
            "icons": icons,
        }
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    temporary.replace(destination)
    return manifest


def read_manifest(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        try:
            manifest = json.loads(archive.read("manifest.json").decode("utf-8-sig"))
        except KeyError:
            raise ValueError(_("El zip no es un pack de Transmuta (falta manifest.json)")) from None
    if manifest.get("format") not in FORMATS:
        raise ValueError(_("El zip no es un pack de Transmuta"))
    if int(manifest.get("version", 0)) > 1:
        raise ValueError(_("El pack es de una versión más nueva de Transmuta"))
    return manifest


def import_pack(path: Path, use_theme: bool = False) -> dict:
    """Instala estilos y símbolos y fusiona las siluetas elegidas. No toca la barra:
    eso lo decide la GUI después (aplicar el estilo del pack o no)."""
    manifest = read_manifest(path)
    builtin = {style["id"] for style in list_styles() if style.get("_builtin")}
    installed_styles, installed_glyphs, skipped = [], [], []
    total = 0
    with zipfile.ZipFile(path) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            total += member.file_size
            if member.file_size > MAX_MEMBER or total > MAX_TOTAL:
                raise ValueError(_("El pack es demasiado grande"))
            parts = member.filename.replace("\\", "/").split("/")
            if len(parts) != 2:
                continue
            folder, name = parts
            if folder == "styles" and name.endswith(".json"):
                try:
                    style = json.loads(archive.read(member).decode("utf-8-sig"))
                    if style.get("id") in builtin:
                        skipped.append(style.get("id"))
                        continue
                    save_user_style(style)
                    installed_styles.append(style["id"])
                except (ValueError, KeyError, TypeError) as exc:
                    skipped.append(f"{name}: {exc}")
            elif folder == "glyphs" and Path(name).suffix.lower() in GLYPH_EXTENSIONS and re.fullmatch(r"[\w.\- ]+", name):
                target = glyphs_dir() / Path(name).name
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, open(target, "wb") as handle:
                    shutil.copyfileobj(source, handle)
                installed_glyphs.append(target.name)
    config = read_config()
    overrides = dict(config.get("mask_overrides", {}))
    for name, value in (manifest.get("mask_overrides") or {}).items():
        value = str(value)
        if value.startswith("file:") and Path(value[5:]).name not in installed_glyphs:
            continue
        overrides[str(name)] = value
    config["mask_overrides"] = overrides
    if use_theme and isinstance(manifest.get("theme_styles"), dict):
        config["follow_theme"] = bool(manifest.get("follow_theme"))
        config["theme_styles"] = {k: v for k, v in manifest["theme_styles"].items() if k in ("dark", "light")}
    write_config(config)
    return {"manifest": manifest, "styles": installed_styles, "glyphs": installed_glyphs, "skipped": skipped,
            "overrides": len(manifest.get("mask_overrides") or {})}


__all__ = ["export_pack", "import_pack", "read_manifest", "user_styles_dir"]
