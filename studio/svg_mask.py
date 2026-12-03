"""Rasterizador SVG mínimo y sin dependencias para símbolos monocromos.

Cubre lo que usan los iconos de marcas y de interfaz (Simple Icons, Lucide, Tabler, Material…):
<path> con todos los comandos (M L H V C S Q T A Z, absolutos y relativos, banderas de arco
compactas), <rect>, <circle>, <ellipse>, <polygon>, <polyline>, <line>, grupos <g> y
transformaciones matrix/translate/scale/rotate. Relleno con regla par-impar y trazos.
No soporta texto, degradados, máscaras, <use> ni CSS: no los necesita un símbolo de barra.
"""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageDraw

Matrix = tuple[float, float, float, float, float, float]  # a b c d e f
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def multiply(m: Matrix, n: Matrix) -> Matrix:
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return (a * A + c * B, b * A + d * B, a * C + c * D, b * C + d * D, a * E + c * F + e, b * E + d * F + f)


def apply(m: Matrix, x: float, y: float) -> tuple[float, float]:
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def parse_transform(text: str | None) -> Matrix:
    matrix = IDENTITY
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        values = [float(v) for v in NUMBER.findall(args)]
        if name == "matrix" and len(values) == 6:
            step = tuple(values)
        elif name == "translate":
            step = (1, 0, 0, 1, values[0] if values else 0, values[1] if len(values) > 1 else 0)
        elif name == "scale":
            sx = values[0] if values else 1
            step = (sx, 0, 0, values[1] if len(values) > 1 else sx, 0, 0)
        elif name == "rotate" and values:
            r = math.radians(values[0])
            step = (math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0)
            if len(values) == 3:
                cx, cy = values[1], values[2]
                step = multiply(multiply((1, 0, 0, 1, cx, cy), step), (1, 0, 0, 1, -cx, -cy))
        else:
            continue
        matrix = multiply(matrix, step)
    return matrix


class PathReader:
    """Lector carácter a carácter: admite '1.5.5', '-1-2' y banderas de arco pegadas ('a1 1 0 011 1')."""

    def __init__(self, text: str):
        self.text, self.i = text, 0

    def skip(self):
        while self.i < len(self.text) and self.text[self.i] in " \t\r\n,":
            self.i += 1

    def command(self) -> str | None:
        self.skip()
        if self.i < len(self.text) and self.text[self.i].isalpha():
            self.i += 1
            return self.text[self.i - 1]
        return None

    def has_number(self) -> bool:
        self.skip()
        return self.i < len(self.text) and (self.text[self.i].isdigit() or self.text[self.i] in "+-.")

    def number(self) -> float:
        self.skip()
        match = NUMBER.match(self.text, self.i)
        if not match:
            raise ValueError(f"Número esperado en la posición {self.i}")
        self.i = match.end()
        return float(match.group())

    def flag(self) -> bool:
        self.skip()
        char = self.text[self.i]
        if char not in "01":
            raise ValueError("Bandera de arco no válida")
        self.i += 1
        return char == "1"


def arc_points(x1, y1, rx, ry, angle, large, sweep, x2, y2) -> list[tuple[float, float]]:
    """Conversión de arco SVG (extremos) a puntos, según la especificación SVG F.6.5."""
    if (x1, y1) == (x2, y2):
        return []
    if rx == 0 or ry == 0:
        return [(x2, y2)]
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(angle % 360)
    cos_p, sin_p = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cos_p * dx + sin_p * dy, -sin_p * dx + cos_p * dy
    scale = (x1p ** 2) / (rx ** 2) + (y1p ** 2) / (ry ** 2)
    if scale > 1:
        rx, ry = rx * math.sqrt(scale), ry * math.sqrt(scale)
    num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
    den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
    coef = math.sqrt(max(0.0, num / den)) if den else 0.0
    if large == sweep:
        coef = -coef
    cxp, cyp = coef * rx * y1p / ry, -coef * ry * x1p / rx
    cx = cos_p * cxp - sin_p * cyp + (x1 + x2) / 2
    cy = sin_p * cxp + cos_p * cyp + (y1 + y2) / 2

    def angle_of(ux, uy, vx, vy):
        value = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return value

    start = angle_of(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    delta = angle_of((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and delta > 0:
        delta -= 2 * math.pi
    elif sweep and delta < 0:
        delta += 2 * math.pi
    steps = max(4, int(abs(delta) / (math.pi / 24)))
    points = []
    for k in range(1, steps + 1):
        t = start + delta * k / steps
        x, y = rx * math.cos(t), ry * math.sin(t)
        points.append((cos_p * x - sin_p * y + cx, sin_p * x + cos_p * y + cy))
    return points


def path_subpaths(d: str) -> list[tuple[list[tuple[float, float]], bool]]:
    """Devuelve subtrayectos como (puntos, cerrado)."""
    reader = PathReader(d)
    subpaths: list[tuple[list, bool]] = []
    current: list = []
    x = y = sx = sy = 0.0
    last_control = None
    last_cmd = ""
    cmd = None

    def finish(closed: bool):
        nonlocal current
        if len(current) > 1:
            subpaths.append((current, closed))
        current = []

    while True:
        new = reader.command()
        if new is not None:
            cmd = new
        elif cmd is None or not reader.has_number():
            break
        rel = cmd.islower()
        c = cmd.upper()
        if c == "Z":
            finish(True)
            x, y = sx, sy
            last_cmd, last_control = "Z", None
            if new is None:
                break
            continue
        if c == "M":
            finish(False)
            nx, ny = reader.number(), reader.number()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            sx, sy = x, y
            current = [(x, y)]
            cmd = "l" if rel else "L"  # pares siguientes son líneas
            last_control = None
        elif c == "L":
            nx, ny = reader.number(), reader.number()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            current.append((x, y))
            last_control = None
        elif c == "H":
            nx = reader.number()
            x = x + nx if rel else nx
            current.append((x, y))
            last_control = None
        elif c == "V":
            ny = reader.number()
            y = y + ny if rel else ny
            current.append((x, y))
            last_control = None
        elif c in "CS":
            if c == "C":
                x1, y1 = reader.number(), reader.number()
                if rel:
                    x1, y1 = x + x1, y + y1
            else:
                x1, y1 = (2 * x - last_control[0], 2 * y - last_control[1]) if last_control and last_cmd in "CS" else (x, y)
            x2, y2, ex, ey = reader.number(), reader.number(), reader.number(), reader.number()
            if rel:
                x2, y2, ex, ey = x + x2, y + y2, x + ex, y + ey
            for k in range(1, 17):
                t = k / 16
                mt = 1 - t
                current.append((mt ** 3 * x + 3 * mt * mt * t * x1 + 3 * mt * t * t * x2 + t ** 3 * ex,
                                mt ** 3 * y + 3 * mt * mt * t * y1 + 3 * mt * t * t * y2 + t ** 3 * ey))
            last_control = (x2, y2)
            x, y = ex, ey
        elif c in "QT":
            if c == "Q":
                x1, y1 = reader.number(), reader.number()
                if rel:
                    x1, y1 = x + x1, y + y1
            else:
                x1, y1 = (2 * x - last_control[0], 2 * y - last_control[1]) if last_control and last_cmd in "QT" else (x, y)
            ex, ey = reader.number(), reader.number()
            if rel:
                ex, ey = x + ex, y + ey
            for k in range(1, 13):
                t = k / 12
                mt = 1 - t
                current.append((mt * mt * x + 2 * mt * t * x1 + t * t * ex, mt * mt * y + 2 * mt * t * y1 + t * t * ey))
            last_control = (x1, y1)
            x, y = ex, ey
        elif c == "A":
            rx, ry, angle = reader.number(), reader.number(), reader.number()
            large, sweep = reader.flag(), reader.flag()
            ex, ey = reader.number(), reader.number()
            if rel:
                ex, ey = x + ex, y + ey
            current.extend(arc_points(x, y, rx, ry, angle, large, sweep, ex, ey))
            x, y = ex, ey
            last_control = None
        else:
            raise ValueError(f"Comando SVG no soportado: {cmd}")
        last_cmd = c
    finish(False)
    return subpaths


def ellipse_points(cx, cy, rx, ry, steps=64):
    return [(cx + rx * math.cos(2 * math.pi * k / steps), cy + ry * math.sin(2 * math.pi * k / steps)) for k in range(steps)]


def length(value, default=0.0) -> float:
    match = NUMBER.match(str(value or "").strip())
    return float(match.group()) if match else default


def style_attrs(element, inherited: dict) -> dict:
    attrs = dict(inherited)
    for key in ("fill", "stroke", "stroke-width", "fill-rule", "display", "visibility", "opacity", "fill-opacity"):
        if element.get(key) is not None:
            attrs[key] = element.get(key).strip()
    for part in (element.get("style") or "").split(";"):
        if ":" in part:
            key, value = part.split(":", 1)
            if key.strip() in ("fill", "stroke", "stroke-width", "fill-rule", "display", "visibility", "opacity", "fill-opacity"):
                attrs[key.strip()] = value.strip()
    return attrs


def element_shapes(tag: str, el) -> list[tuple[list, bool]]:
    if tag == "path":
        return path_subpaths(el.get("d") or "")
    if tag == "rect":
        x, y, w, h = (length(el.get(k)) for k in ("x", "y", "width", "height"))
        if w <= 0 or h <= 0:
            return []
        rx = length(el.get("rx"), -1)
        ry = length(el.get("ry"), -1)
        rx, ry = (ry if rx < 0 else rx), (rx if ry < 0 else ry)
        rx, ry = max(0, min(rx, w / 2)), max(0, min(ry, h / 2))
        if rx <= 0 or ry <= 0:
            return [([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True)]
        d = (f"M{x + rx},{y} H{x + w - rx} A{rx},{ry} 0 0 1 {x + w},{y + ry} V{y + h - ry} "
             f"A{rx},{ry} 0 0 1 {x + w - rx},{y + h} H{x + rx} A{rx},{ry} 0 0 1 {x},{y + h - ry} "
             f"V{y + ry} A{rx},{ry} 0 0 1 {x + rx},{y} Z")
        return path_subpaths(d)
    if tag == "circle":
        r = length(el.get("r"))
        return [(ellipse_points(length(el.get("cx")), length(el.get("cy")), r, r), True)] if r > 0 else []
    if tag == "ellipse":
        rx, ry = length(el.get("rx")), length(el.get("ry"))
        return [(ellipse_points(length(el.get("cx")), length(el.get("cy")), rx, ry), True)] if rx > 0 and ry > 0 else []
    if tag in ("polygon", "polyline"):
        values = [float(v) for v in NUMBER.findall(el.get("points") or "")]
        points = list(zip(values[0::2], values[1::2]))
        return [(points, tag == "polygon")] if len(points) > 1 else []
    if tag == "line":
        return [([(length(el.get("x1")), length(el.get("y1"))), (length(el.get("x2")), length(el.get("y2")))], False)]
    return []


def render_svg(text: str, size: int = 512) -> Image.Image:
    """Devuelve una máscara L de size×size (255 = símbolo)."""
    root = ET.fromstring(text)
    view = [float(v) for v in NUMBER.findall(root.get("viewBox") or "")]
    if len(view) == 4 and view[2] > 0 and view[3] > 0:
        vx, vy, vw, vh = view
    else:
        vx, vy, vw, vh = 0.0, 0.0, length(root.get("width"), 24) or 24, length(root.get("height"), 24) or 24
    scale = size / max(vw, vh)
    ox, oy = (size - vw * scale) / 2, (size - vh * scale) / 2
    base: Matrix = (scale, 0, 0, scale, ox - vx * scale, oy - vy * scale)
    mask = Image.new("L", (size, size), 0)
    root_attrs = style_attrs(root, {"fill": "#000", "stroke": "none", "stroke-width": "1"})

    def walk(element, matrix: Matrix, attrs: dict):
        tag = element.tag.split("}")[-1]
        if tag in ("defs", "clipPath", "mask", "title", "desc", "metadata", "style", "symbol", "linearGradient", "radialGradient", "pattern"):
            return
        attrs = style_attrs(element, attrs)
        if attrs.get("display") == "none" or attrs.get("visibility") == "hidden":
            return
        matrix = multiply(matrix, parse_transform(element.get("transform")))
        shapes = element_shapes(tag, element)
        if shapes:
            paint(shapes, matrix, attrs, tag)
        for child in element:
            walk(child, matrix, attrs)

    def paint(shapes, matrix, attrs, tag):
        nonlocal mask
        opacity = length(attrs.get("opacity"), 1) * length(attrs.get("fill-opacity"), 1)
        transformed = [([apply(matrix, x, y) for x, y in points], closed) for points, closed in shapes]
        fill = attrs.get("fill", "#000").lower()
        if fill not in ("none", "transparent", "") and tag != "line":
            layer = Image.new("L", (size, size), 0)
            for points, _closed in transformed:
                if len(points) < 3:
                    continue
                single = Image.new("L", (size, size), 0)
                ImageDraw.Draw(single).polygon(points, fill=255)
                layer = ImageChops.logical_xor(layer.convert("1"), single.convert("1")).convert("L")
            if opacity < 1:
                layer = layer.point(lambda v: round(v * opacity))
            mask = ImageChops.lighter(mask, layer)
        stroke = attrs.get("stroke", "none").lower()
        if stroke not in ("none", "transparent", ""):
            unit = math.sqrt(abs(matrix[0] * matrix[3] - matrix[1] * matrix[2])) or 1
            width = max(1, round(length(attrs.get("stroke-width"), 1) * unit))
            layer = Image.new("L", (size, size), 0)
            draw = ImageDraw.Draw(layer)
            for points, closed in transformed:
                line = points + [points[0]] if closed else points
                draw.line(line, fill=255, width=width, joint="curve")
                radius = width / 2
                for px_, py_ in (line[0], line[-1]):
                    draw.ellipse((px_ - radius, py_ - radius, px_ + radius, py_ + radius), fill=255)
            mask = ImageChops.lighter(mask, layer)

    walk(root, base, root_attrs)
    return mask
