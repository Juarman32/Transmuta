"""Muestrario de packs para el README: cada pack con símbolos genéricos (sin logos de terceros).

Uso (desde la raíz del repositorio):
    python tools/showcase.py docs/img/packs-light.png
    python tools/showcase.py docs/img/packs-dark.png dark
"""
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "studio"))

FONT_CANDIDATES = ("C:/Windows/Fonts/seguisym.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def glyph_mask(char: str) -> np.ndarray:
    """Símbolo de la fuente centrado en 256×256 y ajustado a 200 px, como una silueta de app."""
    path = next(p for p in FONT_CANDIDATES if Path(p).is_file())
    big = Image.new("L", (600, 600), 0)
    ImageDraw.Draw(big).text((300, 300), char, font=ImageFont.truetype(path, 400), fill=255, anchor="mm")
    crop = big.crop(big.getbbox())
    scale = 200 / max(crop.size)
    crop = crop.resize((max(1, round(crop.width * scale)), max(1, round(crop.height * scale))), Image.Resampling.LANCZOS)
    canvas = Image.new("L", (256, 256), 0)
    canvas.paste(crop, ((256 - crop.width) // 2, (256 - crop.height) // 2))
    return np.asarray(canvas, dtype=np.float32) / 255.0


import engine  # noqa: E402
import i18n  # noqa: E402
from renderers import app_tint  # noqa: E402

# «Iconos originales» de mentira: cada símbolo con un degradado, para los packs que usan los colores de la app.
SYMBOLS = (("♥", (255, 92, 92), (190, 20, 40)), ("✈", (90, 190, 255), (20, 90, 200)), ("♞", (255, 180, 90), (170, 90, 30)),
           ("⚙", (120, 220, 140), (30, 130, 70)), ("☂", (200, 140, 255), (110, 50, 190)))


def main() -> None:
    out = Path(sys.argv[1])
    dark = len(sys.argv) > 2 and sys.argv[2] == "dark"
    i18n.set_language("en")
    scratch = Path(tempfile.mkdtemp())
    masks, originals = [], []
    for index, (char, top, bottom) in enumerate(SYMBOLS):
        mask = Image.fromarray((glyph_mask(char) * 255).astype("uint8"), "L")
        gradient = Image.new("RGBA", mask.size)
        pixels = gradient.load()
        for y in range(mask.height):
            t = y / (mask.height - 1)
            color = tuple(round(top[i] * (1 - t) + bottom[i] * t) for i in range(3)) + (255,)
            for x in range(mask.width):
                pixels[x, y] = color
        gradient.putalpha(mask)
        path = scratch / f"original{index}.png"
        gradient.save(path)
        masks.append(mask)
        originals.append(str(path))

    packs = engine.list_packs()
    cell, pad = 72, 12
    width, height = pad + len(packs) * (cell + pad), pad + len(masks) * (cell + pad) + 26
    image = Image.new("RGBA", (width, height), (13, 17, 23, 255) if dark else (255, 255, 255, 255))
    font_path = next((p for p in FONT_CANDIDATES if Path(p).is_file()), "DejaVuSans.ttf")
    font = ImageFont.truetype(font_path.replace("seguisym", "segoeui"), 12)
    draw = ImageDraw.Draw(image)
    for column, pack in enumerate(packs):
        variant = "line-oscuro" if pack["id"] == "line" and not dark else pack["default"]["id"]
        style = engine.get_style(variant)
        x = pad + column * (cell + pad)
        for row, (mask, original) in enumerate(zip(masks, originals)):
            tile = engine.render(mask, cell, engine.with_tint(style, original, app_tint(original)))
            image.alpha_composite(tile, (x, pad + row * (cell + pad)))
        draw.text((x + cell / 2, height - 16), pack["name"], font=font, fill=(201, 209, 217) if dark else (36, 41, 47), anchor="mm")
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    print(out, image.size)


if __name__ == "__main__":
    main()
