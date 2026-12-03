"""Banner animado del README (como el de Omnia): SVG vectorial de 1280×420.

A la izquierda, un icono del pack Mono cuyo símbolo fluye de una forma a otra como una mancha de
tinta (Rorschach). Cómo se consigue sin JavaScript (GitHub muestra el SVG como imagen):
  - cada símbolo es un <path> sacado de la fuente, y su opacidad se funde con el siguiente (SMIL);
  - un filtro desenfoca el conjunto y vuelve a umbralizar el canal alfa ("gooey"): las dos formas
    se funden en una sola mancha;
  - un ruido desplaza los bordes solo a mitad del cambio, así la tinta tiembla y vuelve a asentarse.
A la derecha, «TRANSMUTA» en matriz de puntos y el lema, en el idioma de cada README.

Uso (desde la raíz del repositorio):  python tools/banner.py
Genera docs/img/banner.svg (español), banner.en.svg y banner.zh-CN.svg.
"""
from __future__ import annotations

from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ("C:/Windows/Fonts/seguisym.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
SYMBOLS = "♥✿⚙♞✈☂"
HOLD, MORPH = 1.5, 1.3                       # segundos quieto y segundos cambiando
ACCENT = "#7C8CFF"                           # acento de la interfaz de Transmuta
CENTER, TILE = (250, 210), 236               # el icono ocupa el sitio del anillo de Omnia
GLYPH = 116                                  # lado de la caja del símbolo (142 de 256 en Mono, menos aire)

TEXTS = {
    "es": ("banner.svg", "Transmuta, alquimia para tu barra de tareas: un icono que cambia de forma como una mancha de tinta",
           "ALQUIMIA PARA TU BARRA DE TAREAS", "Todos tus iconos, en un solo estilo.", "$ Transmuta.exe  →  8 packs · 24 temas"),
    "en": ("banner.en.svg", "Transmuta, alchemy for your taskbar: an icon that changes shape like an inkblot",
           "ALCHEMY FOR YOUR TASKBAR", "All your icons, in one style.", "$ Transmuta.exe  →  8 packs · 24 themes"),
    "zh": ("banner.zh-CN.svg", "Transmuta，任务栏图标炼金术：一个像墨迹一样变换形状的图标",
           "任务栏图标炼金术", "所有图标，统一风格。", "$ Transmuta.exe  →  8 个图标包 · 24 个主题"),
}

# Letras de 5×7 puntos, como la cabecera de Omnia.
DOTS = {
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
}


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


def banner(language: str, ttf: TTFont) -> str:
    filename, label, kicker, tagline, command = TEXTS[language]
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

    # Título en matriz de puntos (14 px entre puntos, para que quepan nueve letras)
    pitch, radius, x0, y0 = 14, 4.8, 440, 92
    dots, column = [], 0
    for letter in "TRANSMUTA":
        for row, bits in enumerate(DOTS[letter]):
            for col, bit in enumerate(bits):
                if bit == "1":
                    x = x0 + (column + col) * pitch
                    dots.append(f'<circle class="punto" style="animation-delay:{(column + col) * 0.06:.2f}s" '
                                f'cx="{x}" cy="{y0 + row * pitch}" r="{radius}"/>')
        column += 6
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
<style>
.punto{{fill:#f2f2f2;animation:encender 6s ease-in-out infinite}}
.cursor{{animation:parpadeo 1.1s steps(1) infinite}}
@keyframes encender{{0%,100%{{fill-opacity:.92}}8%{{fill-opacity:.25}}16%{{fill-opacity:.92}}}}
@keyframes parpadeo{{50%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{.punto,.cursor{{animation:none}}}}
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
{chr(10).join(dots)}
<circle cx="445" cy="243" r="5" fill="{ACCENT}"/>
<text x="460" y="249" font-family="{mono}" font-size="17" letter-spacing="4" fill="#bdbdbd">{kicker}</text>
<text x="440" y="293" font-family="{sans}" font-size="27" fill="#f2f2f2">{tagline}</text>
<text x="440" y="329" font-family="{mono}" font-size="15" fill="#8a8a8a">{command}<tspan class="cursor" fill="{ACCENT}"> ▍</tspan></text>
</svg>
'''


def main() -> None:
    ttf = font()
    out = ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    for language, (filename, *_rest) in TEXTS.items():
        path = out / filename
        path.write_text(banner(language, ttf), encoding="utf-8")
        print(path, path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
