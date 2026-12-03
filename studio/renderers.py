"""Renderizadores de los packs de iconos.

Todos reciben la misma silueta (máscara L) y la reinterpretan con un lenguaje visual propio.
Así cualquier app instalada tiene icono en todos los packs, con la silueta que el usuario
haya elegido o importado. Los colores salen de style["colors"], que una paleta puede
sustituir por roles (bg, surface, fg, muted, accent, accent2).

Cada renderer devuelve una imagen RGBA size×size con el exterior transparente y ajusta el
detalle al tamaño (por ejemplo, sin rejilla ni brillo a 16 px).
"""
from __future__ import annotations

import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

# ---------------------------------------------------------------------------
# Color
# ---------------------------------------------------------------------------


def rgba(value: str, alpha: int | None = None) -> tuple[int, int, int, int]:
    text = str(value).strip().lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    if len(text) == 6:
        text += "FF"
    r, g, b, a = (int(text[i:i + 2], 16) for i in (0, 2, 4, 6))
    return (r, g, b, a if alpha is None else alpha)


def to_hex(color) -> str:
    return "#{:02X}{:02X}{:02X}".format(*color[:3])


def mix(a: str, b: str, t: float) -> str:
    ca, cb = rgba(a), rgba(b)
    return to_hex(tuple(round(ca[i] + (cb[i] - ca[i]) * t) for i in range(3)))


def lighten(color: str, t: float) -> str:
    return mix(color, "#FFFFFF", t)


def darken(color: str, t: float) -> str:
    return mix(color, "#000000", t)


def luminance(color: str) -> float:
    r, g, b, _a = rgba(color)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def on_color(color: str) -> str:
    return "#111111" if luminance(color) > 0.62 else "#FFFFFF"


# ---------------------------------------------------------------------------
# Utilidades de forma
# ---------------------------------------------------------------------------


def fit(mask: Image.Image, width: int, height: int) -> Image.Image:
    scale = min(width / mask.width, height / mask.height)
    size = (max(1, round(mask.width * scale)), max(1, round(mask.height * scale)))
    return mask.resize(size, Image.Resampling.LANCZOS)


def centered(canvas: int, layer: Image.Image, dy: int = 0) -> tuple[int, int]:
    return (canvas - layer.width) // 2, (canvas - layer.height) // 2 + dy


def colored(mask: Image.Image, color: str) -> Image.Image:
    layer = Image.new("RGBA", mask.size, rgba(color))
    alpha = mask if rgba(color)[3] == 255 else ImageChops.multiply(mask, Image.new("L", mask.size, rgba(color)[3]))
    layer.putalpha(alpha)
    return layer


def gradient(size: tuple[int, int], top: str, bottom: str, middle: str | None = None) -> Image.Image:
    width, height = size
    column = Image.new("RGBA", (1, height))
    for y in range(height):
        t = y / max(1, height - 1)
        if middle:
            color = mix(top, middle, t * 2) if t < 0.5 else mix(middle, bottom, (t - 0.5) * 2)
        else:
            color = mix(top, bottom, t)
        column.putpixel((0, y), rgba(color))
    return column.resize((width, height), Image.Resampling.NEAREST)


def squircle(size: int, inset: float, exponent: float = 4.0) -> Image.Image:
    """Superelipse (forma de iconos tipo Tela/macOS)."""
    mask = Image.new("L", (size, size), 0)
    center, radius = size / 2, size / 2 - inset
    points = []
    for step in range(256):
        angle = 2 * math.pi * step / 256
        c, s = math.cos(angle), math.sin(angle)
        x = radius * math.copysign(abs(c) ** (2 / exponent), c)
        y = radius * math.copysign(abs(s) ** (2 / exponent), s)
        points.append((center + x, center + y))
    ImageDraw.Draw(mask).polygon(points, fill=255)
    return mask


def rounded(size: int, inset: float, radius: float) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((inset, inset, size - inset - 1, size - inset - 1), radius=radius, fill=255)
    return mask


def clip(layer: Image.Image, shape: Image.Image) -> Image.Image:
    alpha = ImageChops.multiply(layer.getchannel("A"), shape)
    layer = layer.copy()
    layer.putalpha(alpha)
    return layer


def finish(image: Image.Image, size: int) -> Image.Image:
    return image if image.width == size else image.resize((size, size), Image.Resampling.LANCZOS)


def ss_for(size: int) -> int:
    return 8 if size <= 48 else 4 if size <= 128 else 2


# ---------------------------------------------------------------------------
# Packs
# ---------------------------------------------------------------------------


WIN95_PLUS = (
    # 16 colores estándar de Windows 95…
    "#000000", "#800000", "#008000", "#808000", "#000080", "#800080", "#008080", "#C0C0C0",
    "#808080", "#FF0000", "#00FF00", "#FFFF00", "#0000FF", "#FF00FF", "#00FFFF", "#FFFFFF",
    # …y 16 tonos intermedios para que los iconos modernos no queden planos.
    "#FF8000", "#804000", "#FFC080", "#FFFF80", "#80FF80", "#80FFFF", "#8080FF", "#FF80C0",
    "#404040", "#E0E0E0", "#0080FF", "#00A000", "#C00000", "#4080C0", "#A0A0A4", "#FFE0A0",
)
_SOURCES: dict = {}


def _load_source(path: str) -> Image.Image | None:
    """Icono original en color (cacheado: se usa en cada tamaño del ICO)."""
    if not path:
        return None
    if path not in _SOURCES:
        try:
            with Image.open(path) as source:
                image = source.convert("RGBA")
            box = image.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
            _SOURCES[path] = image.crop(box) if box else None
        except OSError:
            _SOURCES[path] = None
        if len(_SOURCES) > 64:
            _SOURCES.pop(next(iter(_SOURCES)))
    return _SOURCES[path]


def _quantize(rgb, palette, dither: bool):
    import numpy as np

    colors = np.array([rgba(color)[:3] for color in palette], dtype=np.float32)
    values = rgb.astype(np.float32)
    if dither:
        bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32)
        height, width = values.shape[:2]
        tile = np.tile(bayer, (height // 4 + 1, width // 4 + 1))[:height, :width]
        values = values + ((tile + 0.5) / 16 - 0.5)[:, :, None] * 36
    distance = ((values[:, :, None, :] - colors[None, None, :, :]) ** 2).sum(axis=3)
    return colors[distance.argmin(axis=2)].astype(np.uint8), colors


def _nearest(color, colors):
    import numpy as np

    return colors[((colors - np.array(color, dtype=np.float32)) ** 2).sum(axis=1).argmin()].astype(np.uint8)


def _pixel_sprite(mask: Image.Image, box: int, grid: int, style: dict) -> Image.Image:
    """Sprite en pixel art: colores del icono original (o del símbolo) reducidos a la paleta,
    contorno negro, luz arriba-izquierda y sombra abajo-derecha, como los iconos de Windows 95."""
    import numpy as np

    c = style["colors"]
    palette = list(style.get("_palette_colors") or style.get("pixel_palette") or WIN95_PLUS)
    source = _load_source(style.get("_source", ""))
    if source is not None:
        scale = min(box / source.width, box / source.height)
        small = source.resize((max(1, round(source.width * scale)), max(1, round(source.height * scale))), Image.Resampling.BOX)
        rgb = np.asarray(small.convert("RGB"))
        alpha = np.asarray(small.getchannel("A")) > 120
    else:
        scale = min(box / mask.width, box / mask.height)
        small = mask.resize((max(1, round(mask.width * scale)), max(1, round(mask.height * scale))), Image.Resampling.BOX)
        alpha = np.asarray(small) > 110
        base = np.array(rgba(c["fg"])[:3], dtype=np.uint8)
        rgb = np.broadcast_to(base, alpha.shape + (3,)).copy()
        if c.get("fg") and c.get("surface"):
            palette = palette + [c["fg"]]
    quantized, colors = _quantize(rgb, palette, dither=grid >= 32 and source is not None)
    height, width = alpha.shape
    padded = np.pad(alpha, 1)
    top = ~padded[:-2, 1:-1]
    left = ~padded[1:-1, :-2]
    bottom = ~padded[2:, 1:-1]
    right = ~padded[1:-1, 2:]
    image = np.zeros((height + 2, width + 2, 4), dtype=np.uint8)
    if grid >= 20:
        for y in range(height):
            for x in range(width):
                if not alpha[y, x]:
                    continue
                pixel = quantized[y, x].astype(np.float32)
                if top[y, x] or left[y, x]:
                    quantized[y, x] = _nearest(pixel + (255 - pixel) * 0.45, colors)
                elif bottom[y, x] or right[y, x]:
                    quantized[y, x] = _nearest(pixel * 0.55, colors)
    image[1:-1, 1:-1, :3] = quantized
    image[1:-1, 1:-1, 3] = alpha * 255
    # Contorno exterior de 1 px con el color más oscuro de la paleta.
    darkest = colors[(colors * np.array([0.2126, 0.7152, 0.0722])).sum(axis=1).argmin()].astype(np.uint8)
    shape = np.pad(alpha, 1)
    grown = shape.copy()
    grown[1:, :] |= shape[:-1, :]
    grown[:-1, :] |= shape[1:, :]
    grown[:, 1:] |= shape[:, :-1]
    grown[:, :-1] |= shape[:, 1:]
    ring = grown & ~shape
    image[ring, :3] = darkest
    image[ring, 3] = 255
    return Image.fromarray(image, "RGBA")


def retro95(mask: Image.Image, size: int, style: dict) -> Image.Image:
    """Windows 95: pixel art de verdad a resolución nativa (o a 32/24 y escalado sin suavizar).
    Variante «botón»: el icono dentro de un botón gris con bisel de 1-2 px."""
    c = style["colors"]
    if size <= 40:
        grid = size
    elif size % 32 == 0:
        grid = 32
    elif size % 24 == 0:
        grid = 24
    else:
        grid = size // 2
    image = Image.new("RGBA", (grid, grid), (0, 0, 0, 0))
    if style.get("retro_tile", "none") == "button":
        face = c["surface"]
        light, shade, dark = lighten(face, 0.75), darken(face, 0.33), darken(face, 0.85)
        draw = ImageDraw.Draw(image)
        m = max(0, round(grid * 0.04))
        x0, y0, x1, y1 = m, m, grid - 1 - m, grid - 1 - m
        draw.rectangle((x0, y0, x1, y1), fill=rgba(face))
        bevel = 2 if grid >= 30 else 1
        for i in range(bevel):
            draw.line((x0 + i, y0 + i, x1 - i, y0 + i), fill=rgba(light if i == 0 else lighten(face, 0.4)))
            draw.line((x0 + i, y0 + i, x0 + i, y1 - i), fill=rgba(light if i == 0 else lighten(face, 0.4)))
            draw.line((x0 + i, y1 - i, x1 - i, y1 - i), fill=rgba(dark if i == 0 else shade))
            draw.line((x1 - i, y0 + i, x1 - i, y1 - i), fill=rgba(dark if i == 0 else shade))
        box = grid - 2 * (m + bevel) - max(4, round(grid * 0.22))
    else:
        box = grid - 2 - max(0, round(grid * 0.04))
    sprite = _pixel_sprite(mask, box, grid, style)
    image.alpha_composite(sprite, ((grid - sprite.width) // 2, (grid - sprite.height) // 2))
    return image.resize((size, size), Image.Resampling.NEAREST)


def synthwave(mask: Image.Image, size: int, style: dict) -> Image.Image:
    """Atardecer synthwave: cielo morado, rejilla en perspectiva, símbolo con degradado de neón y brillo."""
    c = style["colors"]
    ss = ss_for(size)
    canvas = size * ss
    k = canvas / 256
    shape = rounded(canvas, 10 * k, 52 * k)
    tile = gradient((canvas, canvas), c["bg"], c["surface"])
    if size >= 32:
        grid = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
        draw = ImageDraw.Draw(grid)
        horizon = canvas * 0.64
        color = rgba(c["accent2"], 120)
        width = max(1, round(2.2 * k))
        for i in range(1, 7):
            y = horizon + (canvas - horizon) * (i / 6) ** 1.8
            draw.line((0, y, canvas, y), fill=color, width=width)
        for i in range(-6, 7):
            draw.line((canvas / 2 + i * 14 * k, horizon, canvas / 2 + i * 70 * k, canvas), fill=color, width=width)
        draw.line((0, horizon, canvas, horizon), fill=rgba(c["accent"], 170), width=width)
        tile.alpha_composite(grid)
        sun = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
        radius = 70 * k
        ImageDraw.Draw(sun).ellipse((canvas / 2 - radius, horizon - radius * 1.25, canvas / 2 + radius, horizon + radius * 0.75),
                                    fill=rgba(c["accent"], 70))
        tile.alpha_composite(sun.filter(ImageFilter.GaussianBlur(10 * k)))
    tile = clip(tile, shape)
    glyph = fit(mask, round(140 * k), round(140 * k))
    gx, gy = centered(canvas, glyph, round(-6 * k))
    if size >= 24:
        glow = Image.new("L", (canvas, canvas), 0)
        glow.paste(glyph, (gx, gy))
        glow = glow.filter(ImageFilter.GaussianBlur(9 * k))
        tile.alpha_composite(clip(colored(glow, c["accent"]), shape))
    fill = gradient(glyph.size, c.get("fg", "#FFE36E"), c["accent2"], c["accent"])
    fill.putalpha(glyph)
    tile.alpha_composite(fill, (gx, gy))
    border = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle((10 * k, 10 * k, canvas - 10 * k - 1, canvas - 10 * k - 1), radius=52 * k,
                                             outline=rgba(c["accent"], 200), width=max(1, round(4 * k)))
    tile.alpha_composite(border)
    return finish(tile, size)


def dotmatrix(mask: Image.Image, size: int, style: dict) -> Image.Image:
    """Matriz de puntos (estilo fuente ndot): el símbolo se muestrea en una rejilla de puntos."""
    c = style["colors"]
    ss = ss_for(size)
    canvas = size * ss
    k = canvas / 256
    shape = rounded(canvas, 10 * k, 64 * k) if style.get("shape", "round") == "round" else squircle(canvas, 10 * k)
    tile = Image.new("RGBA", (canvas, canvas), rgba(c["bg"]))
    tile = clip(tile, shape)
    if size < 28:
        # A 16-24 px los puntos no se distinguen: símbolo sólido con el mismo color.
        glyph = fit(mask, round(150 * k), round(150 * k))
        tile.alpha_composite(colored(glyph, c["fg"]), centered(canvas, glyph))
        return finish(tile, size)
    cells = max(9, min(17, round(size / 2.4)))
    area = 150 * k
    sample = fit(mask, cells, cells)
    cell = area / cells
    origin_x = (canvas - sample.width * cell) / 2
    origin_y = (canvas - sample.height * cell) / 2
    draw = ImageDraw.Draw(tile)
    radius = cell * 0.40
    dot = rgba(c["fg"])
    for y in range(sample.height):
        for x in range(sample.width):
            value = sample.getpixel((x, y))
            if value > 95:
                cx, cy = origin_x + (x + 0.5) * cell, origin_y + (y + 0.5) * cell
                r = radius if value > 170 else radius * 0.72
                draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=dot)
    if size >= 32 and c.get("accent"):
        r = 9 * k
        draw.ellipse((canvas - 52 * k - r, 52 * k - r, canvas - 52 * k + r, 52 * k + r), fill=rgba(c["accent"]))
    if c.get("border"):
        ImageDraw.Draw(tile).rounded_rectangle((10 * k, 10 * k, canvas - 10 * k - 1, canvas - 10 * k - 1), radius=64 * k,
                                               outline=rgba(c["border"]), width=max(1, round(3 * k)))
    return finish(tile, size)


def tela(mask: Image.Image, size: int, style: dict) -> Image.Image:
    """Plano y colorido: superelipse con el color de la app en degradado, símbolo blanco y sombra larga."""
    c = style["colors"]
    ss = ss_for(size)
    canvas = size * ss
    k = canvas / 256
    base = style.get("_tint") or c["accent"]
    top, bottom = (c["accent"], c["accent2"]) if style.get("_palette") else (lighten(base, 0.18), darken(base, 0.12))
    shape = squircle(canvas, 12 * k)
    tile = clip(gradient((canvas, canvas), top, bottom), shape)
    glyph = fit(mask, round(132 * k), round(132 * k))
    gx, gy = centered(canvas, glyph)
    if size >= 32:
        shadow = Image.new("L", (canvas, canvas), 0)
        steps = round(60 * k)
        for i in range(0, steps, max(1, round(k))):
            shadow.paste(glyph, (gx + i, gy + i), glyph)
        shadow = ImageChops.multiply(shadow, Image.new("L", shadow.size, 60))
        tile.alpha_composite(clip(colored(shadow, darken(bottom, 0.5)), shape))
    tile.alpha_composite(colored(glyph, c.get("fg") or on_color(top)), (gx, gy))
    return finish(tile, size)


def _erode(image: Image.Image, radius: int) -> Image.Image:
    """Erosión por pasos de 3×3: mismo resultado que un núcleo grande, mucho más rápida."""
    for _ in range(max(0, radius)):
        image = image.filter(ImageFilter.MinFilter(3))
    return image


def _dilate(image: Image.Image, radius: int) -> Image.Image:
    for _ in range(max(0, radius)):
        image = image.filter(ImageFilter.MaxFilter(3))
    return image


def _area(image: Image.Image) -> int:
    return image.histogram()[255]


def line(mask: Image.Image, size: int, style: dict) -> Image.Image:
    """Iconos de línea (estilo Windows 10): solo el contorno del símbolo, sin fondo.
    La silueta se suaviza, se limpia de motas y se cierra antes de trazar, para que las
    máscaras con degradados (Firefox, Edge…) no salgan con el trazo roto."""
    c = style["colors"]
    ss = 4 if size <= 64 else 2
    canvas = size * ss
    k = canvas / 256
    glyph = fit(mask, round(200 * k), round(200 * k))
    pad = round(8 * k)
    work = Image.new("L", (glyph.width + 2 * pad, glyph.height + 2 * pad), 0)
    work.paste(glyph, (pad, pad))
    soft = work.filter(ImageFilter.GaussianBlur(max(0.8, 0.9 * k)))
    binary = soft.point(lambda v: 255 if v > 110 else 0)
    loose = work.point(lambda v: 255 if v > 40 else 0)
    if _area(binary) < 0.5 * _area(loose):
        # Siluetas de trazo fino o con mucho degradado: el desenfoque las borraría.
        binary = work.point(lambda v: 255 if v > 70 else 0)
    stroke = max(ss, round(size / 18 * ss))  # 1 px a 16-24, más grueso arriba
    speck = 1
    binary = _dilate(_erode(binary, speck), speck)   # quita solo motas de menos de un píxel real
    if _area(binary) == 0:
        binary = loose
    eroded = _erode(binary, stroke)
    # Si la silueta ya es de trazos finos (p. ej. «Contorno»), contornearla duplicaría las líneas.
    outline = binary if _area(eroded) < 0.04 * max(1, _area(binary)) else ImageChops.subtract(binary, eroded)
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    image.alpha_composite(colored(outline, c["fg"]), centered(canvas, outline))
    if c.get("accent") and size >= 32:
        r = 10 * k
        ImageDraw.Draw(image).ellipse((canvas - 30 * k - r, canvas - 30 * k - r, canvas - 30 * k + r, canvas - 30 * k + r), fill=rgba(c["accent"]))
    return finish(image, size)


def sweet(mask: Image.Image, size: int, style: dict) -> Image.Image:
    """Caramelo pastel: círculo con degradado suave, brillo arriba y símbolo con sombra blanda."""
    c = style["colors"]
    ss = ss_for(size)
    canvas = size * ss
    k = canvas / 256
    shape = Image.new("L", (canvas, canvas), 0)
    ImageDraw.Draw(shape).ellipse((10 * k, 10 * k, canvas - 10 * k, canvas - 10 * k), fill=255)
    tile = clip(gradient((canvas, canvas), c["accent"], c["accent2"]), shape)
    glyph = fit(mask, round(128 * k), round(128 * k))
    gx, gy = centered(canvas, glyph, round(4 * k))
    if size >= 24:
        shadow = Image.new("L", (canvas, canvas), 0)
        shadow.paste(glyph, (gx, gy + round(8 * k)))
        shadow = shadow.filter(ImageFilter.GaussianBlur(7 * k))
        tile.alpha_composite(clip(colored(shadow, darken(c["accent2"], 0.35) + "AA"), shape))
    tile.alpha_composite(colored(glyph, c.get("fg") or on_color(mix(c["accent"], c["accent2"], 0.5))), (gx, gy))
    if size >= 32:
        gloss = Image.new("L", (canvas, canvas), 0)
        ImageDraw.Draw(gloss).ellipse((48 * k, 22 * k, canvas - 48 * k, 104 * k), fill=70)
        gloss = gloss.filter(ImageFilter.GaussianBlur(6 * k))
        tile.alpha_composite(clip(colored(gloss, "#FFFFFF"), shape))
    ring = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((10 * k, 10 * k, canvas - 10 * k, canvas - 10 * k), outline=rgba(lighten(c["accent"], 0.5), 200),
                                 width=max(1, round(3 * k)))
    tile.alpha_composite(ring)
    return finish(tile, size)


def metro(mask: Image.Image, size: int, style: dict) -> Image.Image:
    """Mosaico de Windows 8/10: cuadrado plano de un color y símbolo blanco."""
    c = style["colors"]
    ss = ss_for(size)
    canvas = size * ss
    k = canvas / 256
    color = c["accent"] if style.get("_palette") or not style.get("_tint") else style["_tint"]
    tile = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    ImageDraw.Draw(tile).rectangle((12 * k, 12 * k, canvas - 12 * k - 1, canvas - 12 * k - 1), fill=rgba(color))
    glyph = fit(mask, round(120 * k), round(120 * k))
    tile.alpha_composite(colored(glyph, c.get("fg") or on_color(color)), centered(canvas, glyph))
    return finish(tile, size)


RENDERERS = {
    "retro95": retro95,
    "synthwave": synthwave,
    "dotmatrix": dotmatrix,
    "tela": tela,
    "line": line,
    "sweet": sweet,
    "metro": metro,
}


# ---------------------------------------------------------------------------
# Color de la app (para packs que lo usan)
# ---------------------------------------------------------------------------


def app_tint(path: str, fallback: str = "#5B6CFF") -> str:
    """Color más representativo del icono original: el tono saturado más frecuente."""
    try:
        import numpy as np

        with Image.open(path) as source:
            image = source.convert("RGBA").resize((64, 64), Image.Resampling.BOX)
        array = np.asarray(image, dtype=np.float32) / 255.0
        rgb, alpha = array[:, :, :3], array[:, :, 3]
        maximum, minimum = rgb.max(axis=2), rgb.min(axis=2)
        saturation = (maximum - minimum) / np.maximum(maximum, 1e-5)
        useful = (alpha > 0.6) & (saturation > 0.28) & (maximum > 0.22)
        if useful.sum() < 12:
            return fallback
        pixels = rgb[useful]
        keys = (pixels * 7).astype(int)
        codes = keys[:, 0] * 64 + keys[:, 1] * 8 + keys[:, 2]
        values, counts = np.unique(codes, return_counts=True)
        best = values[int(np.argmax(counts))]
        chosen = pixels[codes == best].mean(axis=0)
        color = to_hex(tuple(int(v * 255) for v in chosen))
        # Evita mosaicos casi negros o casi blancos.
        if luminance(color) < 0.18:
            color = lighten(color, 0.25)
        elif luminance(color) > 0.85:
            color = darken(color, 0.25)
        return color
    except Exception:
        return fallback
