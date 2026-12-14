"""Animación «Cómo funciona» del README: SVG de 1280×540, sin JavaScript (GitHub lo muestra como imagen).

Cinco pasos en bucle, con un cursor que hace lo que haría el usuario:
  1. La barra de tareas, con cada icono a su aire.
  2. Se prueban packs en la ventana de Transmuta: la vista previa cambia, la barra no.
  3. «Aplicar «Mono» a todos»: una ola transmuta toda la barra.
  4. Se ancla una app nueva y el watcher la transmuta sola.
  5. «Revertir al estado anterior» deshace el último cambio si no convence.
Los iconos los dibuja el propio motor de Transmuta a partir de símbolos genéricos (sin logos de nadie).

Uso (desde la raíz del repositorio):  python tools/tutorial.py
Genera docs/img/tutorial.svg (español), tutorial.en.svg y tutorial.zh-CN.svg.
"""
from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "studio"))

SYMBOL_FONTS = ("C:/Windows/Fonts/seguisym.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
ACCENT, TOTAL = "#7C8CFF", 18.0
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
SANS = "-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,'Microsoft YaHei','PingFang SC','Noto Sans CJK SC',sans-serif"

# Apps de mentira: símbolo, colores y forma del icono «original» (placa de color o símbolo suelto)
APPS = (("♥", (255, 92, 92), (190, 20, 40), True), ("✈", (90, 190, 255), (20, 90, 200), False),
        ("♞", (255, 180, 90), (170, 90, 30), True), ("⚙", (120, 220, 140), (30, 130, 70), False),
        ("☂", (200, 140, 255), (110, 50, 190), True), ("✿", (255, 140, 200), (200, 60, 140), False),
        ("♪", (255, 214, 90), (200, 140, 20), True))
NEW_APP = ("★", (90, 230, 220), (20, 140, 150), True)
PACKS = (("mono-dark", "Mono"), ("retro95-color", "Retro 95"), ("synthwave-sunset", "Synthwave"), ("dotmatrix-noche", "Dot Matrix"),
         ("tela-color", "Tela"), ("line-claro", "Línea"), ("sweet-pastel", "Sweet"), ("metro-app", "Metro"))
TRIED = (1, 2, 0)  # se prueba Retro 95, luego Synthwave y se queda en Mono

TEXTS = {
    "es": {"file": "tutorial.svg",
           "label": "Cómo funciona Transmuta: eliges un pack, lo aplicas a toda la barra y el watcher transmuta solo las apps que anclas después",
           "steps": ("Tu barra de tareas: cada icono a su aire", "Elige un pack: mirar no cambia nada",
                     "«Aplicar a todos» transmuta toda la barra", "Anclas una app nueva y el watcher la transmuta sola",
                     "¿No te convence? «Revertir» deshace el último cambio"),
           "apply_any": "Aplicar este estilo a todos", "apply": "Aplicar «{name}» a todos", "revert": "Revertir al estado anterior",
           "preview": "Vista previa", "watcher": "Watcher activo", "packs": "Packs"},
    "en": {"file": "tutorial.en.svg",
           "label": "How Transmuta works: pick a pack, apply it to the whole taskbar and the watcher transmutes the apps you pin later on its own",
           "steps": ("Your taskbar: every icon its own way", "Pick a pack: looking changes nothing",
                     "“Apply to all” transmutes the whole taskbar", "Pin a new app and the watcher transmutes it on its own",
                     "Not convinced? “Revert” undoes the last change"),
           "apply_any": "Apply this style to all", "apply": "Apply “{name}” to all", "revert": "Revert to previous state",
           "preview": "Preview", "watcher": "Watcher running", "packs": "Packs"},
    "zh": {"file": "tutorial.zh-CN.svg",
           "label": "Transmuta 的工作方式：选择图标包，应用到整个任务栏，之后固定的应用由监视器自动转换",
           "steps": ("你的任务栏：图标各不相同", "选择图标包：预览不会改变任何东西", "“应用到全部”会转换整个任务栏",
                     "固定新应用，监视器会自动转换它", "不满意？“恢复”可撤销上一次更改"),
           "apply_any": "将此样式应用到全部", "apply": "将“{name}”应用到全部", "revert": "恢复到之前的状态",
           "preview": "预览", "watcher": "监视器运行中", "packs": "图标包"},
}

# Momentos clave (segundos)
STEP_STARTS = (0.0, 2.6, 6.6, 9.8, 14.2)
PICKS = (3.4, 4.4, 5.4)          # clics en los packs probados
APPLY_CLICK, WAVE_START, WAVE_STEP, FADE = 7.4, 7.7, 0.12, 0.45
NEW_PIN, WATCHER_PULSE, NEW_CONVERT = 10.4, 11.9, 12.4
REVERT_HOVER, RESET = 15.2, 17.3

# Geometría
WIN = (250, 120, 780, 262)        # x, y, ancho, alto de la ventana
PREVIEW = (282, 166, 140)         # x, y, lado
CHIP, CHIP_GAP = 52, 18
CHIPS_X, CHIPS_Y = 470, 166
BTN_X, BTN_W = 770, 236
BAR = (230, 438, 820, 66)
ICON, ICON_X0, ICON_GAP = 46, 316, 60


def pack_name(name: str, language: str) -> str:
    """Nombre del pack como lo muestra la app en ese idioma (studio/translations.py)."""
    from translations import CATALOG

    if language == "es" or name not in CATALOG:
        return name
    return CATALOG[name][0 if language == "en" else 1]


def fmt(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".")


def anim(attribute: str, points, discrete: bool = False, transform: str = "") -> str:
    """<animate> (o <animateTransform>) de todo el ciclo a partir de (segundo, valor)."""
    points = sorted(points)
    if points[0][0] > 0:
        points = [(0.0, points[0][1])] + points
    if points[-1][0] < TOTAL:
        points = points + [(TOTAL, points[-1][1])]
    times, values, last = [], [], -1.0
    for t, v in points:
        t = max(t / TOTAL, last + 1e-4) if last >= 0 else 0.0
        times.append(min(t, 1.0))
        values.append(v if isinstance(v, str) else fmt(v))
        last = t
    times[-1] = 1.0
    mode = ' calcMode="discrete"' if discrete else ""
    common = f'dur="{TOTAL}s" repeatCount="indefinite"{mode} keyTimes="{";".join(fmt(t) for t in times)}" values="{";".join(values)}"'
    if transform:
        return f'<animateTransform attributeName="transform" type="{transform}" {common}/>'
    return f'<animate attributeName="{attribute}" {common}/>'


def images() -> dict[str, str]:
    """Iconos originales y transmutados (motor de Transmuta), en PNG base64."""
    from PIL import Image, ImageDraw, ImageFont

    import engine
    import i18n
    from renderers import app_tint

    i18n.set_language("es")
    font_path = next(path for path in SYMBOL_FONTS if Path(path).is_file())
    scratch = Path(tempfile.mkdtemp())

    def encode(image, size: int) -> str:
        image = image.resize((size, size), Image.Resampling.LANCZOS).quantize(colors=128, method=Image.Quantize.FASTOCTREE)
        buffer = BytesIO()
        image.save(buffer, "PNG", optimize=True)
        return base64.b64encode(buffer.getvalue()).decode("ascii")

    def symbol_mask(char: str, box: int) -> Image.Image:
        big = Image.new("L", (600, 600), 0)
        ImageDraw.Draw(big).text((300, 300), char, font=ImageFont.truetype(font_path, 400), fill=255, anchor="mm")
        crop = big.crop(big.getbbox())
        scale = box / max(crop.size)
        crop = crop.resize((max(1, round(crop.width * scale)), max(1, round(crop.height * scale))), Image.Resampling.LANCZOS)
        mask = Image.new("L", (256, 256), 0)
        mask.paste(crop, ((256 - crop.width) // 2, (256 - crop.height) // 2))
        return mask

    def gradient(top, bottom) -> Image.Image:
        image = Image.new("RGBA", (256, 256))
        for y in range(256):
            t = y / 255
            image.paste(tuple(round(top[i] * (1 - t) + bottom[i] * t) for i in range(3)) + (255,), (0, y, 256, y + 1))
        return image

    def original(char, top, bottom, plate) -> tuple[Image.Image, Image.Image, str]:
        mask = symbol_mask(char, 190)
        if plate:  # placa redondeada de color con el símbolo en blanco, como muchos iconos de apps
            icon = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
            shape = Image.new("L", (256, 256), 0)
            ImageDraw.Draw(shape).rounded_rectangle((8, 8, 248, 248), radius=56, fill=255)
            icon.paste(gradient(top, bottom), (0, 0), shape)
            glyph = symbol_mask(char, 140)
            icon.paste((255, 255, 255, 255), (0, 0), glyph)
        else:
            icon = gradient(top, bottom)
            icon.putalpha(mask)
        path = scratch / f"{ord(char)}.png"
        icon.save(path)
        return icon, mask, str(path)

    def styled(mask, path, style_id) -> Image.Image:
        style = engine.with_tint(engine.get_style(style_id), path, app_tint(path))
        return engine.render(mask, 256, style)

    out = {}
    for index, app in enumerate(APPS + (NEW_APP,)):
        icon, mask, path = original(*app)
        out[f"o{index}"] = encode(icon, 92)
        out[f"m{index}"] = encode(styled(mask, path, "mono-dark"), 92)
    sample_icon, sample_mask, sample_path = original(*APPS[1])
    out["p-orig"] = encode(sample_icon, 192)
    for index, (style_id, _name) in enumerate(PACKS):
        tile = styled(sample_mask, sample_path, style_id)
        out[f"c{index}"] = encode(tile, 104)
        out[f"p{index}"] = encode(tile, 192)
    return out


def chip_xy(index: int) -> tuple[float, float]:
    return CHIPS_X + (index % 4) * (CHIP + CHIP_GAP), CHIPS_Y + (index // 4) * (CHIP + 34)


def tutorial(language: str, pictures: dict[str, str]) -> str:
    text = TEXTS[language]
    defs = "\n".join(f'<image id="{key}" width="{92 if key[0] in "om" else (104 if key[0] == "c" else 192)}" '
                     f'height="{92 if key[0] in "om" else (104 if key[0] == "c" else 192)}" href="data:image/png;base64,{data}"/>'
                     for key, data in pictures.items())
    parts = []
    add = parts.append

    # Pasos: número y frase arriba, con puntos de progreso
    for index, phrase in enumerate(text["steps"]):
        start = STEP_STARTS[index]
        end = STEP_STARTS[index + 1] if index + 1 < len(STEP_STARTS) else RESET + 0.4
        points = [(0.0, 1.0 if index == 0 else 0.0)]
        if index:
            points += [(start - 0.01, 0.0), (start + 0.35, 1.0)]
        points += [(end - 0.35, 1.0), (end, 0.0)]
        if index == 0:
            points += [(TOTAL - 0.35, 0.0), (TOTAL, 1.0)]
        add(f'<g opacity="{points[0][1]:.0f}">{anim("opacity", points)}'
            f'<circle cx="86" cy="62" r="17" fill="{ACCENT}"/>'
            f'<text x="86" y="68.5" text-anchor="middle" font-family="{SANS}" font-size="18" font-weight="700" fill="#0b0b10">{index + 1}</text>'
            f'<text x="116" y="70" font-family="{SANS}" font-size="26" fill="#f2f2f2">{phrase}</text></g>')
        progress = [(0.0, 1.0 if index == 0 else 0.35)]
        if index:
            progress += [(start, 0.35), (start + 0.3, 1.0)]
        progress += [(RESET + 0.4, 1.0), (RESET + 0.7, 1.0 if index == 0 else 0.35)]
        add(f'<circle cx="{1110 + index * 22}" cy="62" r="5" fill="{ACCENT}" opacity="{progress[0][1]}">{anim("opacity", progress)}</circle>')

    # Ventana de Transmuta (simplificada)
    wx, wy, ww, wh = WIN
    add(f'<rect x="{wx}" y="{wy}" width="{ww}" height="{wh}" rx="14" fill="#101216" stroke="#ffffff" stroke-opacity="0.10"/>')
    add(f'<rect x="{wx}" y="{wy}" width="{ww}" height="30" rx="14" fill="#16191f"/><rect x="{wx}" y="{wy + 16}" width="{ww}" height="14" fill="#16191f"/>')
    add(f'<text x="{wx + 18}" y="{wy + 20}" font-family="{SANS}" font-size="13" fill="#bdbdbd">Transmuta</text>')
    for k, color in enumerate(("#3a3d44", "#3a3d44", "#3a3d44")):
        add(f'<circle cx="{wx + ww - 22 - k * 18}" cy="{wy + 15}" r="5" fill="{color}"/>')
    # Vista previa
    px, py, side = PREVIEW
    add(f'<rect x="{px - 6}" y="{py - 6}" width="{side + 12}" height="{side + 12}" rx="18" fill="#0a0b0e"/>')
    add(f'<use href="#p-orig" transform="translate({px} {py}) scale({side / 192:.4f})" opacity="1">'
        f'{anim("opacity", [(0, 1), (PICKS[0], 1), (PICKS[0] + 0.25, 0), (RESET, 0), (RESET + 0.5, 1)])}</use>')
    for order, pack in enumerate(TRIED):
        begin = PICKS[order]
        finish = PICKS[order + 1] if order + 1 < len(TRIED) else RESET
        add(f'<use href="#p{pack}" transform="translate({px} {py}) scale({side / 192:.4f})" opacity="0">'
            f'{anim("opacity", [(0, 0), (begin, 0), (begin + 0.25, 1), (finish, 1), (finish + 0.25 if order + 1 < len(TRIED) else finish + 0.5, 0)])}</use>')
    add(f'<text x="{px + side / 2}" y="{py + side + 30}" text-anchor="middle" font-family="{SANS}" font-size="13" fill="#8a8a8a">{text["preview"]}</text>')
    # Packs
    add(f'<text x="{CHIPS_X}" y="{CHIPS_Y - 14}" font-family="{MONO}" font-size="11" letter-spacing="2" fill="#8a8a8a">{text["packs"].upper()}</text>')
    for index, (_style, name) in enumerate(PACKS):
        x, y = chip_xy(index)
        add(f'<use href="#c{index}" transform="translate({x} {y}) scale({CHIP / 104:.4f})"/>')
        add(f'<text x="{x + CHIP / 2}" y="{y + CHIP + 17}" text-anchor="middle" font-family="{SANS}" font-size="12" fill="#a8a8a8">{pack_name(name, language)}</text>')
    ring_points = [(0.0, f"{chip_xy(TRIED[0])[0]} {chip_xy(TRIED[0])[1]}")]
    for order, pack in enumerate(TRIED):
        x, y = chip_xy(pack)
        ring_points.append((PICKS[order], f"{x} {y}"))
    add(f'<g opacity="0">{anim("opacity", [(0, 0), (PICKS[0], 0), (PICKS[0] + 0.2, 1), (RESET, 1), (RESET + 0.4, 0)])}'
        f'<g>{anim("", ring_points, discrete=True, transform="translate")}'
        f'<rect x="-5" y="-5" width="{CHIP + 10}" height="{CHIP + 10}" rx="14" fill="none" stroke="{ACCENT}" stroke-width="3"/></g></g>')
    # Botones
    bx = BTN_X
    hero_y, hero_h = 172, 54
    add(f'<rect x="{bx}" y="{hero_y}" width="{BTN_W}" height="{hero_h}" rx="10" fill="{ACCENT}">'
        f'{anim("fill", [(0, ACCENT), (APPLY_CLICK - 0.05, ACCENT), (APPLY_CLICK, "#5a68d8"), (APPLY_CLICK + 0.35, ACCENT)])}</rect>')
    labels = [text["apply_any"]] + [text["apply"].format(name=pack_name(PACKS[pack][1], language)) for pack in TRIED]
    switches = [0.0] + list(PICKS)
    for order, label in enumerate(labels):
        start = switches[order]
        finish = switches[order + 1] if order + 1 < len(switches) else RESET + 0.3
        points = [(0.0, 1.0 if order == 0 else 0.0)]
        if order:
            points += [(start, 0.0), (start + 0.01, 1.0)]
        points += [(finish, 1.0), (finish + 0.01, 0.0)]
        if order == 0:
            points += [(RESET + 0.3, 0.0), (RESET + 0.31, 1.0)]
        add(f'<text x="{bx + BTN_W / 2}" y="{hero_y + 33}" text-anchor="middle" font-family="{SANS}" font-size="15" font-weight="600" '
            f'fill="#0b0b10" opacity="{points[0][1]:.0f}">✦ {label}{anim("opacity", points, discrete=True)}</text>')
    revert_y = 242
    add(f'<rect x="{bx}" y="{revert_y}" width="{BTN_W}" height="40" rx="10" fill="#1b1e25" stroke="#ffffff" stroke-opacity="0.12">'
        f'{anim("stroke", [(0, "#ffffff"), (REVERT_HOVER - 0.1, "#ffffff"), (REVERT_HOVER, ACCENT), (RESET, ACCENT), (RESET + 0.3, "#ffffff")])}'
        f'{anim("stroke-opacity", [(0, 0.12), (REVERT_HOVER - 0.1, 0.12), (REVERT_HOVER, 1), (RESET, 1), (RESET + 0.3, 0.12)])}</rect>')
    add(f'<text x="{bx + BTN_W / 2}" y="{revert_y + 25}" text-anchor="middle" font-family="{SANS}" font-size="13" fill="#d0d0d0">↶ {text["revert"]}</text>')
    watcher_y = 318
    add(f'<circle cx="{bx + 10}" cy="{watcher_y - 4}" r="5" fill="#3fb950">'
        f'{anim("r", [(0, 5), (WATCHER_PULSE, 5), (WATCHER_PULSE + 0.25, 9), (WATCHER_PULSE + 0.5, 5), (WATCHER_PULSE + 0.75, 9), (WATCHER_PULSE + 1.0, 5)])}</circle>')
    add(f'<text x="{bx + 24}" y="{watcher_y + 1}" font-family="{SANS}" font-size="13" fill="#9a9a9a">{text["watcher"]}</text>')

    # Barra de tareas
    bar_x, bar_y, bar_w, bar_h = BAR
    add(f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="12" fill="#1c1c1f" stroke="#ffffff" stroke-opacity="0.08"/>')
    sx, sy = bar_x + 30, bar_y + 21
    for dx, dy in ((0, 0), (13, 0), (0, 13), (13, 0 + 13)):
        add(f'<rect x="{sx + dx}" y="{sy + dy}" width="11" height="11" rx="2" fill="#4cc2ff"/>')
    icon_y = bar_y + (bar_h - ICON) / 2
    scale = f"{ICON / 92:.4f}"
    for index in range(len(APPS)):
        x = ICON_X0 + index * ICON_GAP
        wave = WAVE_START + index * WAVE_STEP
        add(f'<use href="#o{index}" transform="translate({x} {icon_y}) scale({scale})" opacity="1">'
            f'{anim("opacity", [(0, 1), (wave, 1), (wave + FADE, 0), (RESET, 0), (RESET + 0.5, 1)])}</use>')
        add(f'<use href="#m{index}" transform="translate({x} {icon_y}) scale({scale})" opacity="0">'
            f'{anim("opacity", [(0, 0), (wave, 0), (wave + FADE, 1), (RESET, 1), (RESET + 0.5, 0)])}</use>')
    new_x = ICON_X0 + len(APPS) * ICON_GAP
    new = len(APPS)
    add(f'<g opacity="0">{anim("opacity", [(0, 0), (NEW_PIN, 0), (NEW_PIN + 0.4, 1), (RESET, 1), (RESET + 0.5, 0)])}'
        f'<g>{anim("", [(0, "0 24"), (NEW_PIN, "0 24"), (NEW_PIN + 0.45, "0 0")], transform="translate")}'
        f'<use href="#o{new}" transform="translate({new_x} {icon_y}) scale({scale})" opacity="1">'
        f'{anim("opacity", [(0, 1), (NEW_CONVERT, 1), (NEW_CONVERT + FADE, 0)])}</use>'
        f'<use href="#m{new}" transform="translate({new_x} {icon_y}) scale({scale})" opacity="0">'
        f'{anim("opacity", [(0, 0), (NEW_CONVERT, 0), (NEW_CONVERT + FADE, 1)])}</use></g></g>')
    # destello del watcher sobre la app nueva
    add(f'<circle cx="{new_x + ICON / 2}" cy="{icon_y + ICON / 2}" r="30" fill="none" stroke="#3fb950" stroke-width="3" opacity="0">'
        f'{anim("opacity", [(0, 0), (NEW_CONVERT - 0.1, 0), (NEW_CONVERT, 0.9), (NEW_CONVERT + 0.6, 0)])}'
        f'{anim("r", [(0, 24), (NEW_CONVERT, 24), (NEW_CONVERT + 0.6, 40)])}</circle>')

    # Cursor
    def chip_center(pack):
        x, y = chip_xy(pack)
        return x + CHIP * 0.55, y + CHIP * 0.6

    rest = (1120, 360)
    path = [(0.0, rest), (2.8, rest)]
    for order, pack in enumerate(TRIED):
        path += [(PICKS[order] - 0.35, chip_center(pack)), (PICKS[order] + 0.25, chip_center(pack))]
    hero = (bx + BTN_W * 0.62, hero_y + hero_h * 0.6)
    # tras aplicar sale hacia la derecha (sin pasar por «Revertir») y vuelve a su sitio
    path += [(APPLY_CLICK - 0.4, hero), (APPLY_CLICK + 0.3, hero), (8.2, (1110, hero_y + 20)), (8.9, rest), (REVERT_HOVER - 0.5, rest),
             (REVERT_HOVER, (bx + BTN_W * 0.6, revert_y + 26)), (RESET, (bx + BTN_W * 0.6, revert_y + 26)), (TOTAL, rest)]
    cursor_points = [(t, f"{x:.1f} {y:.1f}") for t, (x, y) in path]
    clicks = list(PICKS) + [APPLY_CLICK]
    ripple_r, ripple_o = [(0, 0)], [(0, 0)]
    for click in clicks:
        ripple_r += [(click - 0.01, 0), (click, 4), (click + 0.4, 22)]
        ripple_o += [(click - 0.01, 0), (click, 0.8), (click + 0.4, 0)]
    add(f'<g>{anim("", cursor_points, transform="translate")}'
        f'<circle r="0" fill="none" stroke="#ffffff" stroke-width="2">{anim("r", ripple_r)}{anim("opacity", ripple_o)}</circle>'
        f'<path d="M0 0 L0 22 L6 16.5 L10.5 26 L14 24.3 L9.6 15 L17 15 Z" fill="#ffffff" stroke="#000000" stroke-width="1.4" stroke-linejoin="round"/></g>')

    body = "\n".join(parts)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="540" viewBox="0 0 1280 540" role="img" aria-label="{text["label"]}">
<defs>
<pattern id="reticula" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="12" cy="12" r="1" fill="#ffffff" fill-opacity="0.07"/></pattern>
<radialGradient id="halo" cx="0.5" cy="0.85" r="0.6"><stop offset="0" stop-color="{ACCENT}" stop-opacity="0.14"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>
{defs}
</defs>
<rect width="1280" height="540" rx="18" fill="#050506"/>
<rect width="1280" height="540" rx="18" fill="url(#reticula)"/>
<rect width="1280" height="540" rx="18" fill="url(#halo)"/>
<rect x="0.5" y="0.5" width="1279" height="539" rx="17.5" fill="none" stroke="#ffffff" stroke-opacity="0.08"/>
{body}
</svg>
'''


def main() -> None:
    pictures = images()
    out = ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    for language, data in TEXTS.items():
        path = out / data["file"]
        path.write_text(tutorial(language, pictures), encoding="utf-8")
        print(path, path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
