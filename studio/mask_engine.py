from __future__ import annotations

import csv
import json
import math
import re
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "installed-apps"
ORIGINALS = WORK / "originals"
ICO_DIR = WORK / "ico"
PNG_DIR = WORK / "png"
PREVIEWS = WORK / "previews"
SIZES = (16, 20, 24, 30, 32, 36, 40, 48, 64, 96, 128, 256)
WHITE = (255, 255, 255, 255)
BLACK = (0, 0, 0, 255)
TRANSPARENT = (0, 0, 0, 0)
APPROVED = {
    "Craft Apps Manager (x64)": "07-Craft-Apps-Manager",
    "Firefox": "02-Firefox",
    "Hermes": "04-Hermes",
    "Hush": "09-Hush",
    "OpenCode": "05-OpenCode",
    "Ryujinx": "10-Ryujinx",
    "Steam": "03-Steam",
    "Telegram": "08-Telegram",
    "Visual Studio Code": "06-Visual-Studio-Code",
}


def gaussian_blur(array: np.ndarray, sigma: float) -> np.ndarray:
    """Desenfoque normalizado sin SciPy; solo se usa para el candidato de contorno."""
    scaled = np.clip(array * 255.0, 0, 255).astype(np.uint8)
    image = Image.fromarray(scaled, mode="L")
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius=sigma)), dtype=np.float32) / 255.0


def binary_erosion(array: np.ndarray, iterations: int) -> np.ndarray:
    """MinFilter con ventana impar equivale a repetir erosion binaria 3x3."""
    image = Image.fromarray(array.astype(np.uint8) * 255, mode="L")
    return np.asarray(image.filter(ImageFilter.MinFilter(iterations * 2 + 1))) > 0


def label_components(binary: np.ndarray) -> tuple[np.ndarray, int]:
    """Etiqueta componentes 4-conectados en la malla pequeña de 32x32."""
    height, width = binary.shape
    labels = np.zeros((height, width), dtype=np.int32)
    count = 0
    for y in range(height):
        for x in range(width):
            if not binary[y, x] or labels[y, x]:
                continue
            count += 1
            stack = [(y, x)]
            labels[y, x] = count
            while stack:
                cy, cx = stack.pop()
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < height and 0 <= nx < width and binary[ny, nx] and not labels[ny, nx]:
                        labels[ny, nx] = count
                        stack.append((ny, nx))
    return labels, count


def font(size: int, bold: bool = False):
    return ImageFont.truetype(str(Path(r"C:\Windows\Fonts") / ("segoeuib.ttf" if bold else "segoeui.ttf")), size)


def crop_mask(mask: Image.Image, pad: int = 3) -> Image.Image:
    bbox = mask.point(lambda v: 255 if v > 10 else 0).getbbox()
    if not bbox:
        raise ValueError("Mascara vacia")
    left = max(0, bbox[0] - pad)
    top = max(0, bbox[1] - pad)
    right = min(mask.width, bbox[2] + pad)
    bottom = min(mask.height, bbox[3] + pad)
    return mask.crop((left, top, right, bottom))


def monogram(name: str) -> Image.Image:
    words = re.findall(r"[\w]+", name, flags=re.UNICODE)
    if len(words) >= 2:
        text = (words[0][0] + words[1][0]).upper()
    elif words:
        text = words[0][:2].upper()
    else:
        text = "APP"
    image = Image.new("L", (256, 256), 0)
    draw = ImageDraw.Draw(image)
    f = font(112, True)
    box = draw.textbbox((0, 0), text, font=f)
    draw.text(((256 - (box[2] - box[0])) / 2 - box[0], (256 - (box[3] - box[1])) / 2 - box[1]), text, font=f, fill=255)
    return crop_mask(image, 4)


def candidate_masks(path: Path) -> tuple[dict[str, Image.Image], dict]:
    rgba = np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32) / 255.0
    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    maximum = rgb.max(axis=2)
    minimum = rgb.min(axis=2)
    saturation = (maximum - minimum) / np.maximum(maximum, 1e-5)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    opaque = alpha > 0.45
    if opaque.sum() < 20:
        return {}, {"detail": 0.0}
    values = lum[opaque]
    candidates: dict[str, np.ndarray] = {}
    coverage = float(opaque.mean())
    if coverage < 0.88 and float((alpha < 0.1).mean()) > 0.04:
        candidates["silueta"] = alpha.copy()

    # Color dominante: suele ser el fondo del icono y no el simbolo.
    pixels = rgb[opaque]
    quantized = (pixels * 31).astype(np.uint8)
    keys = quantized[:, 0].astype(np.uint32) * 1024 + quantized[:, 1].astype(np.uint32) * 32 + quantized[:, 2].astype(np.uint32)
    unique, counts = np.unique(keys, return_counts=True)
    dominant = unique[int(np.argmax(counts))]
    selected = keys == dominant
    bg = np.array([
        float(np.median(pixels[selected, 0])),
        float(np.median(pixels[selected, 1])),
        float(np.median(pixels[selected, 2])),
    ])
    distance = np.linalg.norm(rgb - bg.reshape(1, 1, 3), axis=2) / math.sqrt(3.0)
    candidates["fondo-dominante"] = alpha * np.clip((distance - 0.075) / 0.24, 0, 1)

    q55, q92 = np.percentile(values, [55, 92])
    bright = np.clip((lum - q55) / max(q92 - q55, 0.035), 0, 1)
    neutral = np.clip((0.68 - saturation) / 0.38, 0, 1)
    candidates["claro"] = alpha * bright
    candidates["claro-neutro"] = alpha * bright * neutral

    q08, q45 = np.percentile(values, [8, 45])
    dark = np.clip((q45 - lum) / max(q45 - q08, 0.035), 0, 1)
    candidates["oscuro"] = alpha * dark
    candidates["oscuro-neutro"] = alpha * dark * neutral

    # Ultimo recurso para arte complejo: detalle local mas contorno exterior.
    blur = gaussian_blur(lum, sigma=3.0)
    detail = np.abs(lum - blur)
    solid = alpha > 0.45
    outline = solid & ~binary_erosion(solid, iterations=3)
    candidates["contorno"] = np.maximum(alpha * np.clip((detail - 0.02) / 0.16, 0, 1), outline.astype(np.float32) * 0.85)

    result = {}
    for name, array in candidates.items():
        mask = Image.fromarray(np.clip(array * 255, 0, 255).astype(np.uint8), "L")
        try:
            result[name] = crop_mask(mask)
        except ValueError:
            pass
    return result, {"detail": float(values.std()), "coverage": coverage, "dominant_share": float(selected.sum() / len(keys))}


def score_mask(mask: Image.Image, detail: float) -> dict:
    small = Image.new("L", (32, 32), 0)
    scale = min(25 / mask.width, 25 / mask.height)
    resized = mask.resize((max(1, round(mask.width * scale)), max(1, round(mask.height * scale))), Image.Resampling.LANCZOS)
    small.paste(resized, ((32 - resized.width) // 2, (32 - resized.height) // 2))
    a = np.asarray(small, dtype=np.float32) / 255.0
    binary = a > 0.24
    area = float(binary.mean())
    components, count = label_components(binary)
    sizes = np.bincount(components.ravel())[1:] if count else np.array([])
    noise = int((sizes < 2).sum()) if len(sizes) else 0
    bbox_area = mask.width * mask.height
    fill = float((np.asarray(mask) > 24).sum() / max(bbox_area, 1))
    score = 1.0
    score -= abs(area - 0.27) * 1.25
    if area < 0.045 or area > 0.72:
        score -= 0.75
    if count > 14:
        score -= min(0.5, (count - 14) * 0.025)
    score -= min(0.25, noise * 0.025)
    if fill > 0.88 and detail > 0.12:
        score -= 0.45
    if mask.width < 20 or mask.height < 20:
        score -= 0.35
    score += min(0.12, float(a.std()) * 0.25)
    return {"score": round(float(score), 4), "small_area": round(area, 4), "components": int(count), "noise": noise, "fill": round(fill, 4)}


MASK_METHODS = ("silueta", "fondo-dominante", "claro", "claro-neutro", "oscuro", "oscuro-neutro", "contorno", "monograma")


GLYPH_EXTENSIONS = (".svg", ".png", ".ico", ".jpg", ".jpeg", ".bmp", ".webp", ".gif")


def glyphs_dir() -> Path:
    from paths import data_root
    return data_root() / "glyphs"


def glyph_path(override: str) -> Path | None:
    """`file:<nombre>` apunta a data/glyphs; se guarda solo el nombre para que los packs sean portables."""
    if not override.startswith("file:"):
        return None
    name = Path(override[5:]).name
    return glyphs_dir() / name if name else None


def mask_from_file(path: Path) -> Image.Image:
    """Convierte un SVG o una imagen en máscara: transparencia si la hay; si no, luminancia,
    invertida cuando el fondo es claro (símbolo oscuro sobre blanco)."""
    path = Path(path)
    if path.suffix.lower() == ".svg":
        from svg_mask import render_svg
        mask = render_svg(path.read_text(encoding="utf-8", errors="replace"), 512)
        return crop_mask(mask, 6)
    with Image.open(path) as source:
        if source.format == "ICO":
            source.size = max(source.ico.sizes())
        image = source.convert("RGBA")
    image.thumbnail((512, 512), Image.Resampling.LANCZOS)
    array = np.asarray(image, dtype=np.float32) / 255.0
    alpha = array[:, :, 3]
    if float((alpha < 0.5).mean()) > 0.02:
        values = alpha
    else:
        lum = 0.2126 * array[:, :, 0] + 0.7152 * array[:, :, 1] + 0.0722 * array[:, :, 2]
        border = np.concatenate([lum[0], lum[-1], lum[:, 0], lum[:, -1]])
        values = 1.0 - lum if float(border.mean()) > 0.5 else lum
        low, high = np.percentile(values, [5, 95])
        values = np.clip((values - low) / max(high - low, 0.05), 0, 1)
    mask = Image.fromarray(np.clip(values * 255, 0, 255).astype(np.uint8), "L")
    return crop_mask(mask, 6)


def preferred_mask(candidates: dict, detail: float, method: str):
    """Silueta preferida por un pack (p. ej. Línea → claro-neutro), solo si es legible.
    Devuelve (máscara, método, métricas) o None para usar la automática."""
    mask = candidates.get(method) if method else None
    if mask is None:
        return None
    metrics = score_mask(mask, detail)
    if metrics["score"] >= 0.9 and metrics["small_area"] >= 0.12:
        metrics["preferred"] = True
        return mask, method, metrics
    return None


def choose_mask(app: dict) -> tuple[Image.Image, str, dict]:
    """`MaskOverride` (opcional) fuerza un candidato concreto o un símbolo propio (file:…)."""
    forced = app.get("MaskOverride") or ""
    custom = glyph_path(forced)
    if custom is not None:
        if not custom.is_file():
            raise FileNotFoundError(f"No existe el símbolo propio {custom}")
        mask = mask_from_file(custom)
        metrics = score_mask(mask, 0.0)
        metrics["forced"] = True
        return mask, "propio", metrics
    if forced == "monograma":
        return monogram(app["Name"]), "monograma", {"score": 1.0, "forced": True}
    if not app.get("OriginalPng"):
        return monogram(app["Name"]), "monograma-sin-icono", {"score": 1.0}
    candidates, stats = candidate_masks(Path(app["OriginalPng"]))
    if forced and forced in candidates:
        metrics = score_mask(candidates[forced], stats["detail"])
        metrics["forced"] = True
        return candidates[forced], forced, metrics
    if not forced and app.get("PreferredMask"):
        chosen = preferred_mask(candidates, stats["detail"], app["PreferredMask"])
        if chosen:
            return chosen
    overrides = {
        "Craft Anything": "oscuro",
        "DeckCraft": "oscuro",
        "Warcraft III - The Frozen Throne": "contorno",
        "Windows App Cert Kit": "contorno",
    }
    if app["Name"] in overrides and overrides[app["Name"]] in candidates:
        mask = candidates[overrides[app["Name"]]]
        return mask, overrides[app["Name"]], score_mask(mask, stats["detail"])
    best = None
    for method, mask in candidates.items():
        metrics = score_mask(mask, stats["detail"])
        score = metrics["score"]
        if method == "fondo-dominante":
            score += 0.04
        elif method == "silueta" and stats["coverage"] < 0.65:
            score += 0.04
        elif method == "contorno":
            score -= 0.04
        metrics["score"] = round(score, 4)
        if best is None or score > best[2]["score"]:
            best = (mask, method, metrics)
    if best is None or best[2]["score"] < 0.22:
        return monogram(app["Name"]), "monograma-respaldo", {"score": 0.0, "fallback_from": best[1] if best else "none"}
    return best


def render(mask: Image.Image, size: int) -> Image.Image:
    ss = 8 if size <= 48 else 4
    canvas = size * ss
    k = canvas / 256.0
    image = Image.new("RGBA", (canvas, canvas), TRANSPARENT)
    draw = ImageDraw.Draw(image)
    border = max(1.0, size * 5.0 / 256.0)
    draw.rounded_rectangle(tuple(round(v * k) for v in (10, 10, 246, 246)), radius=round(48 * k), fill=BLACK, outline=WHITE, width=max(1, round(border * ss)))
    scale = min((142 * k) / mask.width, (142 * k) / mask.height)
    w, h = max(1, round(mask.width * scale)), max(1, round(mask.height * scale))
    resized = mask.resize((w, h), Image.Resampling.LANCZOS)
    logo = Image.new("RGBA", (w, h), WHITE)
    logo.putalpha(resized)
    image.alpha_composite(logo, (round(canvas / 2 - w / 2), round(canvas / 2 - h / 2)))
    return image.resize((size, size), Image.Resampling.LANCZOS)


def save_icon(mask: Image.Image, ico_path: Path, png_path: Path) -> None:
    frames = {size: render(mask, size) for size in SIZES}
    frames[256].save(png_path, optimize=True)
    frames[256].save(ico_path, format="ICO", sizes=[(s, s) for s in SIZES], append_images=[frames[s] for s in SIZES if s != 256])


def validate_ico(path: Path) -> None:
    with Image.open(path) as image:
        assert set(image.ico.sizes()) == {(s, s) for s in SIZES}, path
        top = image.ico.getimage((256, 256)).convert("RGBA")
        assert top.getpixel((0, 0))[3] == 0, path
        assert top.getpixel((20, 128))[:3] == (0, 0, 0), path
        small = image.ico.getimage((32, 32)).convert("RGBA")
        a = np.asarray(small)
        assert int(((a[:, :, :3].mean(axis=2) > 150) & (a[:, :, 3] > 80)).sum()) >= 8, path


def make_previews(records: list[dict]) -> None:
    for page in range((len(records) + 19) // 20):
        subset = records[page * 20:(page + 1) * 20]
        sheet = Image.new("RGB", (1400, 1040), (22, 22, 22))
        draw = ImageDraw.Draw(sheet)
        draw.text((32, 22), f"Taskbar Mono · aplicaciones instaladas · {page + 1}/{(len(records) + 19) // 20}", font=font(28, True), fill=WHITE)
        draw.text((32, 63), "Generacion local determinista · 20 iconos por hoja", font=font(16), fill=(175, 175, 175))
        for index, record in enumerate(subset):
            col, row = index % 5, index // 5
            x, y = 24 + col * 274, 102 + row * 226
            icon = Image.open(record["Png"]).convert("RGBA").resize((158, 158), Image.Resampling.LANCZOS)
            sheet.paste(icon, (x + 54, y), icon)
            label = record["Name"]
            f = font(15)
            if draw.textlength(label, font=f) > 250:
                while draw.textlength(label + "…", font=f) > 250:
                    label = label[:-1]
                label += "…"
            tw = draw.textlength(label, font=f)
            draw.text((x + (262 - tw) / 2, y + 166), label, font=f, fill=(240, 240, 240))
            method = record["Method"]
            mw = draw.textlength(method, font=font(11))
            draw.text((x + (262 - mw) / 2, y + 190), method, font=font(11), fill=(145, 145, 145))
        sheet.save(PREVIEWS / f"{page + 1:02d}-Pack.png")


def write_reports(records: list[dict]) -> None:
    fields = ["Id", "Name", "Exe", "Method", "Ico", "Png", "Sources", "Shortcuts", "Score", "SmallArea", "Components"]
    with (WORK / "APLICACIONES.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for r in records:
            writer.writerow({k: ("; ".join(r[k]) if isinstance(r.get(k), list) else r.get(k, "")) for k in fields})
    lines = [
        "# Aplicaciones instaladas con icono Taskbar Mono",
        "",
        "Inventario: registro de instalacion, Menu Inicio y anclajes. Deduplicado por ejecutable; sin desinstaladores, actualizadores, runtimes, SDK, componentes de Windows ni instaladores de Package Cache.",
        "",
        f"Total: **{len(records)} aplicaciones**. Cada ICO contiene 12 tamaños (16-256 px).",
        "",
        "| # | Aplicacion | Ejecutable | Metodo | Icono |",
        "|---:|---|---|---|---|",
    ]
    for index, r in enumerate(records, 1):
        safe_name = r["Name"].replace("|", "\\|")
        lines.append(f"| {index} | {safe_name} | `{r['Exe']}` | {r['Method']} | `ico/{Path(r['Ico']).name}` |")
    lines += ["", "Los iconos ya aprobados se reutilizan. `fondo-dominante`, `claro`, `oscuro`, `silueta` y `contorno` son transformaciones locales automaticas; `monograma` indica respaldo cuando no habia icono util.", ""]
    (WORK / "APLICACIONES.md").write_text("\n".join(lines), encoding="utf-8")
    (WORK / "INFORME.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    for directory in (ICO_DIR, PNG_DIR, PREVIEWS):
        directory.mkdir(parents=True, exist_ok=True)
    inventory = json.loads((WORK / "inventory.json").read_text(encoding="utf-8-sig"))
    records = []
    for app in inventory:
        ico_path = ICO_DIR / f"{app['Id']}.ico"
        png_path = PNG_DIR / f"{app['Id']}.png"
        if app["Name"] in APPROVED:
            source = APPROVED[app["Name"]]
            shutil.copy2(ROOT / "ico" / f"{source}.ico", ico_path)
            shutil.copy2(ROOT / "png" / f"{source}.png", png_path)
            method, metrics = "aprobado-anterior", {"score": 1.0}
        else:
            mask, method, metrics = choose_mask(app)
            save_icon(mask, ico_path, png_path)
        validate_ico(ico_path)
        record = dict(app)
        record.update({
            "Ico": str(ico_path), "Png": str(png_path), "Method": method,
            "Score": metrics.get("score"), "SmallArea": metrics.get("small_area"),
            "Components": metrics.get("components"), "Metrics": metrics,
        })
        records.append(record)
        print(f"OK {app['Id']} | {method}")
    write_reports(records)
    make_previews(records)
    # Copia el nuevo icono a la serie de anclados para aplicarlo sin depender del lote.
    craft = next(r for r in records if r["Name"] == "Craft Anything")
    shutil.copy2(craft["Ico"], ROOT / "ico" / "11-Craft-Anything.ico")
    shutil.copy2(craft["Png"], ROOT / "png" / "11-Craft-Anything.png")
    preview = Image.new("RGB", (520, 400), (22, 22, 22))
    draw = ImageDraw.Draw(preview)
    icon = Image.open(craft["Png"]).convert("RGBA")
    preview.paste(icon, (132, 24), icon)
    draw.text((32, 302), "Craft Anything", font=font(25, True), fill=WHITE)
    draw.text((32, 342), f"Metodo: {craft['Method']} · ICO 16-256 px", font=font(15), fill=(175, 175, 175))
    preview.save(PREVIEWS / "Craft-Anything.png")
    methods = {}
    for r in records:
        methods[r["Method"]] = methods.get(r["Method"], 0) + 1
    print(f"GENERATED={len(records)}")
    print("METHODS=" + json.dumps(methods, ensure_ascii=False))


if __name__ == "__main__":
    main()
