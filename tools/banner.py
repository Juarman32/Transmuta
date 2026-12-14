"""Banner animado del README (como el de Omnia): SVG vectorial de 1280×420.

A la izquierda, un icono del pack Mono cuyo símbolo fluye de una forma a otra como una mancha de
tinta (Rorschach). Cómo se consigue sin JavaScript (GitHub muestra el SVG como imagen):
  - cada símbolo es un <path> sacado de la fuente, y su opacidad se funde con el siguiente (SMIL);
  - un filtro desenfoca el conjunto y vuelve a umbralizar el canal alfa ("gooey"): las dos formas
    se funden en una sola mancha;
  - un ruido desplaza los bordes solo a mitad del cambio, así la tinta tiembla y vuelve a asentarse.
A la derecha, «TRANSMUTA» con cada letra convertida en un icono por el propio motor de Transmuta.
Empiezan cada una en un pack distinto (como una barra de tareas sin arreglar) y una ola las
transmuta todas al mismo pack, uno tras otro: Mono, Retro 95, Synthwave, Dot Matrix, Tela, Línea,
Sweet y Metro. Debajo, el nombre del pack y el lema, en el idioma de cada README.

Uso (desde la raíz del repositorio):  python tools/banner.py
Genera docs/img/banner.svg (español), banner.en.svg y banner.zh-CN.svg.
"""
from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path
import sys
import tempfile

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "studio"))
FONTS = ("C:/Windows/Fonts/seguisym.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
SYMBOLS = "♥✿⚙♞✈☂"
HOLD, MORPH = 1.5, 1.3                       # segundos quieto y segundos cambiando
ACCENT = "#7C8CFF"                           # acento de la interfaz de Transmuta
CENTER, TILE = (250, 210), 236               # el icono ocupa el sitio del anillo de Omnia
GLYPH = 116                                  # lado de la caja del símbolo (142 de 256 en Mono, menos aire)

TEXTS = {
    "es": ("banner.svg", "Transmuta, alquimia para tu barra de tareas: las letras de su nombre, cada una en un pack distinto, "
           "se transmutan todas al mismo pack, uno tras otro, junto a un icono que cambia de forma como una mancha de tinta",
           "ALQUIMIA PARA TU BARRA DE TAREAS", "Todos tus iconos, en un solo estilo.", "$ Transmuta.exe  →  8 packs · 24 temas",
           "antes: cada icono a su aire"),
    "en": ("banner.en.svg", "Transmuta, alchemy for your taskbar: the letters of its name, each in a different pack, "
           "all transmute into the same pack, one after another, next to an icon that changes shape like an inkblot",
           "ALCHEMY FOR YOUR TASKBAR", "All your icons, in one style.", "$ Transmuta.exe  →  8 packs · 24 themes",
           "before: every icon its own way"),
    "zh": ("banner.zh-CN.svg", "Transmuta，任务栏图标炼金术：名字的每个字母各用一种图标包，随后依次全部变成同一种图标包，"
           "旁边的图标像墨迹一样变换形状",
           "任务栏图标炼金术", "所有图标，统一风格。", "$ Transmuta.exe  →  8 个图标包 · 24 个主题",
           "之前：各不相同"),
}

# Letras-icono: cada letra es una «app» con su color, dibujada por el motor de Transmuta.
WORD = "TRANSMUTA"
PACKS = (("mono-dark", "Mono"), ("retro95-color", "Retro 95"), ("synthwave-sunset", "Synthwave"), ("dotmatrix-noche", "Dot Matrix"),
         ("tela-color", "Tela"), ("line-claro", "Línea"), ("sweet-pastel", "Sweet"), ("metro-app", "Metro"))
LETTER_COLORS = {"T": ((255, 96, 96), (200, 30, 60)), "R": ((255, 170, 80), (210, 100, 20)), "A": ((250, 214, 80), (200, 150, 20)),
                 "N": ((110, 220, 130), (30, 140, 70)), "S": ((80, 200, 230), (20, 120, 190)), "M": ((110, 140, 255), (50, 70, 200)),
                 "U": ((190, 120, 255), (110, 50, 200))}
LETTER_FONTS = ("C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
TILE_PX, TILE_GAP, TILE_X, TILE_Y = 80, 7, 440, 80     # tamaño en el banner
RENDER_PX = 128                                         # resolución de cada letra (nítida en pantallas HiDPI)
STATE_HOLD, LETTER_FADE, WAVE_STEP = 1.5, 0.55, 0.08    # segundos: quieto, fundido de cada letra, retraso de la ola

def pack_name(name: str, language: str) -> str:
    """Nombre del pack como lo muestra la app en ese idioma (studio/translations.py)."""
    from translations import CATALOG

    if language == "es" or name not in CATALOG:
        return name
    return CATALOG[name][0 if language == "en" else 1]


def font() -> TTFont:
    for path in FONTS:
        if Path(path).is_file():
            return TTFont(path)
    raise SystemExit("No encuentro Segoe UI Symbol ni DejaVu Sans")


def symbol_path(ttf: TTFont, char: str) -> str:
    """Contorno del símbolo centrado en el icono y ajustado a la caja GLYPH × GLYPH."""
    name = ttf.getBestCmap()[ord(char)]
    glyphs = ttf.getGlyphSet()
    bounds = BoundsPen(glyphs)
    glyphs[name].draw(bounds)
    x0, y0, x1, y1 = bounds.bounds
    scale = GLYPH / max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    # y de la fuente hacia arriba → y del SVG hacia abajo
    glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, CENTER[0] - cx * scale, CENTER[1] + cy * scale)))
    return pen.getCommands()


def fmt(values) -> str:
    return ";".join(f"{v:.4f}".rstrip("0").rstrip(".") for v in values)


def timeline():
    """Tiempos clave (0…1) de todo el ciclo y, por símbolo, su opacidad en cada uno."""
    count = len(SYMBOLS)
    total = count * (HOLD + MORPH)
    h, m = HOLD / total, MORPH / total
    times = []
    for i in range(count):
        start = i * (h + m)
        times += [start, start + h, start + h + m / 2]
    times.append(1.0)
    opacity = []
    for i in range(count):
        row = []
        for t in times:
            start = i * (h + m)
            prev_start = ((i - 1) % count) * (h + m) + h  # cuando empieza a aparecer
            if i == 0 and t >= 1 - m:
                value = (t - (1 - m)) / m
            elif start <= t <= start + h:
                value = 1.0
            elif start + h < t <= start + h + m:
                value = 1 - (t - start - h) / m
            elif i > 0 and prev_start <= t < start:
                value = (t - prev_start) / m
            else:
                value = 0.0
            row.append(min(1.0, max(0.0, value)))
        opacity.append(row)
    calm = [1 if (k % 3) == 2 else 0 for k in range(len(times) - 1)] + [0]  # 1 a mitad de cada cambio
    return total, times, opacity, calm


def letter_tiles() -> dict[tuple[str, str], str]:
    """PNG (base64) de cada letra en cada pack, hechos por el motor de Transmuta como si fueran apps."""
    from PIL import Image, ImageDraw, ImageFont

    import engine
    import i18n
    from renderers import app_tint

    i18n.set_language("es")
    font_path = next(path for path in LETTER_FONTS if Path(path).is_file())
    scratch = Path(tempfile.mkdtemp())
    tiles = {}
    for char in sorted(set(WORD)):
        big = Image.new("L", (600, 600), 0)
        ImageDraw.Draw(big).text((300, 300), char, font=ImageFont.truetype(font_path, 420), fill=255, anchor="mm")
        crop = big.crop(big.getbbox())
        scale = 170 / max(crop.size)
        crop = crop.resize((round(crop.width * scale), round(crop.height * scale)), Image.Resampling.LANCZOS)
        mask = Image.new("L", (256, 256), 0)
        mask.paste(crop, ((256 - crop.width) // 2, (256 - crop.height) // 2))
        top, bottom = LETTER_COLORS[char]
        gradient = Image.new("RGBA", (256, 256))
        for y in range(256):
            t = y / 255
            color = tuple(round(top[i] * (1 - t) + bottom[i] * t) for i in range(3)) + (255,)
            gradient.paste(color, (0, y, 256, y + 1))
        gradient.putalpha(mask)
        original = scratch / f"{char}.png"
        gradient.save(original)
        for style_id, _name in PACKS:
            style = engine.with_tint(engine.get_style(style_id), str(original), app_tint(str(original)))
            image = engine.render(mask, RENDER_PX, style)
            image = image.quantize(colors=128, method=Image.Quantize.FASTOCTREE)
            buffer = BytesIO()
            image.save(buffer, "PNG", optimize=True)
            tiles[(char, style_id)] = base64.b64encode(buffer.getvalue()).decode("ascii")
    return tiles


def word_states():
    """Estado 0: cada letra en un pack (mezcla). Estados 1…8: todas en el mismo pack. Cada estado se
    queda quieto STATE_HOLD segundos y luego una ola (letra a letra) lo lleva al siguiente; el último
    vuelve a la mezcla, así el ciclo empieza y acaba igual. Devuelve la duración y, por letra y pack,
    los fotogramas clave (tiempo, opacidad)."""
    count, letters = len(PACKS), len(WORD)
    states = count + 1
    step = STATE_HOLD + LETTER_FADE + WAVE_STEP * (letters - 1)
    total = states * step

    def visible(state: int, letter: int, pack: int) -> float:
        state %= states
        return 1.0 if (letter % count if state == 0 else state - 1) == pack else 0.0

    frames = {}
    for letter in range(letters):
        for pack in range(count):
            points = [(0.0, visible(0, letter, pack))]
            for state in range(states):
                fade = state * step + STATE_HOLD + WAVE_STEP * letter
                points += [(fade, visible(state, letter, pack)), (fade + LETTER_FADE, visible(state + 1, letter, pack))]
            points.append((total, visible(0, letter, pack)))
            frames[(letter, pack)] = points
    return total, step, frames


def keyframes(points, total):
    times, values = [], []
    for t, v in sorted(points):
        t = min(1.0, max(0.0, t / total))
        if times and t <= times[-1]:
            t = times[-1] + 1e-4
        times.append(min(1.0, t))
        values.append(v)
    times[0], times[-1] = 0.0, 1.0
    return fmt(times), fmt(values)


def banner(language: str, ttf: TTFont, tiles: dict) -> str:
    filename, label, kicker, tagline, command, before = TEXTS[language]
    total, times, opacity, calm = timeline()
    key_times = fmt(times)
    splines = ";".join(["0.45 0 0.55 1"] * (len(times) - 1))

    def animate(attribute: str, values) -> str:
        return (f'<animate attributeName="{attribute}" dur="{total:.1f}s" repeatCount="indefinite" calcMode="spline" '
                f'keyTimes="{key_times}" keySplines="{splines}" values="{fmt(values)}"/>')

    blur = [0.6 + 8.4 * c for c in calm]
    wobble = [26 * c for c in calm]
    symbols = "\n".join(
        f'<path d="{symbol_path(ttf, char)}" opacity="{opacity[i][0]:.0f}">{animate("opacity", opacity[i])}</path>'
        for i, char in enumerate(SYMBOLS))

    # Letras-icono: una <image> por letra y pack en <defs>; cada posición las usa y funde.
    word_total, step, frames = word_states()
    images = "\n".join(f'<image id="l-{char}-{style_id}" width="{TILE_PX}" height="{TILE_PX}" href="data:image/png;base64,{data}"/>'
                       for (char, style_id), data in tiles.items())
    uses = []
    for index, char in enumerate(WORD):
        x = TILE_X + index * (TILE_PX + TILE_GAP)
        for pack, (style_id, _name) in enumerate(PACKS):
            key_times_w, values = keyframes(frames[(index, pack)], word_total)
            uses.append(f'<use href="#l-{char}-{style_id}" x="{x}" y="{TILE_Y}" opacity="{values.split(";")[0]}">'
                        f'<animate attributeName="opacity" dur="{word_total:.2f}s" repeatCount="indefinite" '
                        f'keyTimes="{key_times_w}" values="{values}"/></use>')
    # Nombre del pack (o «antes…») bajo las letras: cambia a mitad de cada ola
    names = [before] + [pack_name(name, language) for _id, name in PACKS]
    shift, fade = STATE_HOLD + (step - STATE_HOLD) / 2, 0.25
    captions = []
    for state, name in enumerate(names):
        # El nombre anterior se va del todo antes de que entre el nuevo: nunca se superponen.
        if state == 0:
            points = [(0.0, 1.0), (shift - 2 * fade, 1.0), (shift - fade, 0.0), (word_total - step + shift, 0.0),
                      (word_total - step + shift + fade, 1.0), (word_total, 1.0)]
        else:
            begin = (state - 1) * step + shift
            points = [(0.0, 0.0), (begin, 0.0), (begin + fade, 1.0), (begin + step - 2 * fade, 1.0), (begin + step - fade, 0.0),
                      (word_total, 0.0)]
        kt, values = keyframes(points, word_total)
        prefix = "" if state == 0 else "→ "
        captions.append(f'<text x="{TILE_X + 20}" y="{TILE_Y + TILE_PX + 34}" opacity="{values.split(";")[0]}">{prefix}{name}'
                        f'<animate attributeName="opacity" dur="{word_total:.2f}s" repeatCount="indefinite" keyTimes="{kt}" values="{values}"/></text>')
    mono = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
    sans = "-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,'Microsoft YaHei','PingFang SC','Noto Sans CJK SC',sans-serif"
    left, top = CENTER[0] - TILE / 2, CENTER[1] - TILE / 2
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="420" viewBox="0 0 1280 420" role="img" aria-label="{label}">
<defs>
<pattern id="reticula" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="12" cy="12" r="1" fill="#ffffff" fill-opacity="0.07"/></pattern>
<radialGradient id="halo" cx="0.2" cy="0.5" r="0.45"><stop offset="0" stop-color="{ACCENT}" stop-opacity="0.18"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>
<clipPath id="dentro"><rect x="{left + 6}" y="{top + 6}" width="{TILE - 12}" height="{TILE - 12}" rx="{48 - 6}"/></clipPath>
<filter id="tinta" x="-30%" y="-30%" width="160%" height="160%" color-interpolation-filters="sRGB">
<feTurbulence type="fractalNoise" baseFrequency="0.018" numOctaves="2" seed="7" result="ruido"/>
<feDisplacementMap in="SourceGraphic" in2="ruido" scale="0" xChannelSelector="R" yChannelSelector="G" result="movida">{animate("scale", wobble)}</feDisplacementMap>
<feGaussianBlur in="movida" stdDeviation="0.6" result="borrosa">{animate("stdDeviation", blur)}</feGaussianBlur>
<feColorMatrix in="borrosa" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 30 -13"/>
</filter>
{images}
<style>
.cursor{{animation:parpadeo 1.1s steps(1) infinite}}
@keyframes parpadeo{{50%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{.cursor{{animation:none}}}}
</style>
</defs>
<rect width="1280" height="420" rx="18" fill="#050506"/>
<rect width="1280" height="420" rx="18" fill="url(#reticula)"/>
<rect width="1280" height="420" rx="18" fill="url(#halo)"/>
<rect x="0.5" y="0.5" width="1279" height="419" rx="17.5" fill="none" stroke="#ffffff" stroke-opacity="0.08"/>
<rect x="{left}" y="{top}" width="{TILE}" height="{TILE}" rx="48" fill="#000000" stroke="#f2f2f2" stroke-width="5"/>
<g clip-path="url(#dentro)"><g filter="url(#tinta)" fill="#f2f2f2">
{symbols}
</g></g>
{chr(10).join(uses)}
<circle cx="{TILE_X + 5}" cy="{TILE_Y + TILE_PX + 29}" r="5" fill="{ACCENT}"/>
<g font-family="{mono}" font-size="16" letter-spacing="1" fill="{ACCENT}">
{chr(10).join(captions)}
</g>
<text x="440" y="252" font-family="{mono}" font-size="17" letter-spacing="4" fill="#bdbdbd">{kicker}</text>
<text x="440" y="296" font-family="{sans}" font-size="27" fill="#f2f2f2">{tagline}</text>
<text x="440" y="332" font-family="{mono}" font-size="15" fill="#8a8a8a">{command}<tspan class="cursor" fill="{ACCENT}"> ▍</tspan></text>
</svg>
'''


def main() -> None:
    ttf = font()
    tiles = letter_tiles()
    out = ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    for language, (filename, *_rest) in TEXTS.items():
        path = out / filename
        path.write_text(banner(language, ttf, tiles), encoding="utf-8")
        print(path, path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
