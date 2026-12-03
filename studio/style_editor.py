"""Editor de estilos con vista previa en vivo. Guarda en data/styles/<id>.json."""
from __future__ import annotations

import copy

from PIL import Image, ImageTk

from engine import (
    FALLBACK_ACCENT,
    delete_user_style,
    is_accent,
    render,
    resolve_color,
    save_user_style,
    unique_style_id,
    windows_accent,
)
from i18n import _
import tema
from tema import PALETTE as P

SLIDERS = (
    # (clave, etiqueta, mínimo, máximo, ruta en el estilo)
    ("margin", "Margen", 0, 40, ("tile", "margin")),
    ("radius", "Radio de las esquinas", 0, 118, ("tile", "radius")),
    ("border", "Grosor del borde", 0, 16, ("tile", "border", "width")),
    ("glyph", "Tamaño del símbolo", 60, 210, ("glyph", "max_width")),
    ("opacity", "Opacidad del símbolo", 20, 100, ("glyph", "opacity")),
)
COLORS = (
    ("fill", "Relleno", ("tile", "fill")),
    ("border_color", "Borde", ("tile", "border", "color")),
    ("glyph_color", "Símbolo", ("glyph", "color")),
)


def get_in(data, path):
    for key in path:
        data = data[key]
    return data


def set_in(data, path, value):
    for key in path[:-1]:
        data = data[key]
    data[path[-1]] = value


class StyleEditor:
    def __init__(self, gui, base_style: dict, mask: Image.Image, on_saved, on_deleted=None):
        import tkinter as tk
        from tkinter import ttk

        self.tk, self.ttk, self.gui = tk, ttk, gui
        self.px = gui.px
        self.mask = mask
        self.on_saved, self.on_deleted = on_saved, on_deleted
        self.original = base_style
        self.editing_own = not base_style.get("_builtin", True)
        self.style = {k: copy.deepcopy(v) for k, v in base_style.items() if not k.startswith("_")}
        self.style.setdefault("glyph", {}).setdefault("opacity", 1.0)
        self.photos = {}
        self.render_after = None

        self.win = win = tk.Toplevel(gui.root)
        win.title(_("Editor de estilos"))
        win.configure(bg=P["bg"])
        win.transient(gui.root)
        win.resizable(False, False)
        win.bind("<Escape>", lambda _e: win.destroy())

        body = ttk.Frame(win, style="Panel.TFrame", padding=self.px(18))
        body.grid(row=0, column=0, sticky="nsew", padx=self.px(12), pady=self.px(12))
        controls = ttk.Frame(body, style="Panel.TFrame")
        controls.grid(row=0, column=0, sticky="nw")
        preview = ttk.Frame(body, style="Panel.TFrame")
        preview.grid(row=0, column=1, sticky="n", padx=(self.px(24), 0))

        # Nombre
        ttk.Label(controls, text=_("Nombre").upper(), style="Section.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        name = base_style["name"] if self.editing_own else _("{name} (mío)", name=base_style["name"])
        self.name_var = tk.StringVar(value=name)
        ttk.Entry(controls, textvariable=self.name_var, width=30).grid(row=1, column=0, columnspan=3, sticky="ew", pady=(self.px(4), self.px(14)))

        # Colores
        ttk.Label(controls, text=_("Colores").upper(), style="Section.TLabel").grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, self.px(4)))
        self.color_vars, self.swatches = {}, {}
        row = 3
        for key, label, path in COLORS:
            ttk.Label(controls, text=_(label), style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=self.px(3))
            swatch = tk.Label(controls, width=3, bg=P["elevated"], relief="flat", cursor="hand2",
                              highlightthickness=1, highlightbackground=P["border"])
            swatch.grid(row=row, column=1, sticky="w", padx=(self.px(10), self.px(6)))
            swatch.bind("<Button-1>", lambda _e, k=key: self.pick_color(k))
            var = tk.StringVar(value=str(get_in(self.style, path)))
            entry = ttk.Entry(controls, textvariable=var, width=12)
            entry.grid(row=row, column=2, sticky="w")
            var.trace_add("write", lambda *_a, k=key: self.color_typed(k))
            self.color_vars[key], self.swatches[key] = var, swatch
            row += 1
        tools = ttk.Frame(controls, style="Panel.TFrame")
        tools.grid(row=row, column=0, columnspan=3, sticky="w", pady=(self.px(4), self.px(12)))
        accent = windows_accent()
        ttk.Button(tools, text=_("Borde = acento de Windows"), style="Ghost.TButton",
                   command=lambda: self.color_vars["border_color"].set("accent")).grid(row=0, column=0, sticky="w")
        ttk.Button(tools, text=_("Relleno transparente"), style="Ghost.TButton",
                   command=lambda: self.color_vars["fill"].set("#00000000")).grid(row=0, column=1, sticky="w", padx=(self.px(6), 0))
        hint = _("«accent» usa el color de acento de Windows ({color}) y se actualiza si lo cambias.", color=accent or FALLBACK_ACCENT)
        ttk.Label(controls, text=hint, style="PanelFaint.TLabel", wraplength=self.px(300), justify="left").grid(row=row + 1, column=0, columnspan=3, sticky="w")
        row += 2

        # Deslizadores
        ttk.Label(controls, text=_("Forma").upper(), style="Section.TLabel").grid(row=row, column=0, columnspan=3, sticky="w", pady=(self.px(14), self.px(4)))
        row += 1
        self.slider_vars, self.slider_labels = {}, {}
        for key, label, low, high, path in SLIDERS:
            value = float(get_in(self.style, path))
            if key == "opacity":
                value *= 100
            ttk.Label(controls, text=_(label), style="Panel.TLabel").grid(row=row, column=0, sticky="w")
            var = tk.DoubleVar(value=value)
            scale = ttk.Scale(controls, from_=low, to=high, variable=var, orient="horizontal", length=self.px(170),
                              command=lambda _v, k=key: self.slider_moved(k))
            scale.grid(row=row, column=1, columnspan=2, sticky="w", padx=(self.px(10), 0), pady=self.px(3))
            text = ttk.Label(controls, text="", style="PanelMuted.TLabel", width=5)
            text.grid(row=row, column=3, sticky="e", padx=(self.px(6), 0))
            self.slider_vars[key], self.slider_labels[key] = var, text
            row += 1

        # Vista previa
        ttk.Label(preview, text=_("Vista previa").upper(), style="Section.TLabel").grid(row=0, column=0, sticky="w")
        frame = tk.Frame(preview, bg=P["elevated"], width=self.px(200), height=self.px(200))
        frame.grid(row=1, column=0, pady=(self.px(6), self.px(12)))
        frame.grid_propagate(False)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        self.big = tk.Label(frame, bg=P["elevated"])
        self.big.grid(row=0, column=0)
        self.bars = []
        for background in (P["taskbar_dark"], P["taskbar_light"]):
            strip = tk.Frame(preview, bg=background, padx=self.px(10), pady=self.px(8))
            strip.grid(row=len(self.bars) + 2, column=0, sticky="ew", pady=(0, self.px(6)))
            labels = []
            for size in (16, 24, 32, 48):
                label = tk.Label(strip, bg=background)
                label.pack(side="left", padx=self.px(5))
                labels.append((size, label))
            self.bars.append(labels)

        # Botones
        buttons = ttk.Frame(body, style="Panel.TFrame")
        buttons.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(self.px(18), 0))
        buttons.columnconfigure(0, weight=1)
        if self.editing_own:
            ttk.Button(buttons, text=_("Eliminar"), style="Ghost.TButton", command=self.delete).grid(row=0, column=0, sticky="w")
            ttk.Button(buttons, text=_("Guardar como nuevo"), command=lambda: self.save(as_new=True)).grid(row=0, column=1, padx=(0, self.px(8)))
        ttk.Button(buttons, text=_("Cancelar"), command=win.destroy).grid(row=0, column=2, padx=(0, self.px(8)))
        ttk.Button(buttons, text=_("Guardar") if self.editing_own else _("Guardar estilo"), style="Accent.TButton",
                   command=lambda: self.save(as_new=not self.editing_own)).grid(row=0, column=3)

        for key in self.color_vars:
            self.update_swatch(key)
        for key in self.slider_vars:
            self.update_slider_label(key)
        self.render()
        self.center_on(gui.root)
        tema.dark_title_bar(win)
        win.grab_set()

    def center_on(self, parent) -> None:
        self.win.update_idletasks()
        width, height = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - height) // 3)
        self.win.geometry(f"+{max(0, x)}+{max(0, y)}")

    # ------------------------------------------------------------------ edición
    def pick_color(self, key: str) -> None:
        from tkinter import colorchooser

        current = resolve_color(self.color_vars[key].get())[:7]
        result = colorchooser.askcolor(color=current if len(current) == 7 else "#FFFFFF", parent=self.win, title=_("Elegir color"))
        if result and result[1]:
            self.color_vars[key].set(result[1].upper())

    def valid_color(self, value: str) -> bool:
        if is_accent(value):
            return True
        text = value.strip().lstrip("#")
        return len(text) in (6, 8) and all(c in "0123456789abcdefABCDEF" for c in text)

    def color_typed(self, key: str) -> None:
        value = self.color_vars[key].get().strip()
        if not self.valid_color(value):
            return
        path = next(path for k, _label, path in COLORS if k == key)
        set_in(self.style, path, "accent" if is_accent(value) else "#" + value.lstrip("#").upper())
        self.update_swatch(key)
        self.schedule_render()

    def update_swatch(self, key: str) -> None:
        value = self.color_vars[key].get().strip()
        if not self.valid_color(value):
            return
        color = resolve_color(value)
        transparent = len(color.lstrip("#")) == 8 and color.lstrip("#")[6:].upper() == "00"
        self.swatches[key].configure(bg=P["panel"] if transparent else color[:7], text="∅" if transparent else "", fg=P["muted"])

    def slider_moved(self, key: str) -> None:
        path = next(path for k, *_rest, path in SLIDERS if k == key)
        value = round(self.slider_vars[key].get())
        if key == "opacity":
            set_in(self.style, path, round(value / 100, 2))
        elif key == "glyph":
            self.style["glyph"]["max_width"] = value
            self.style["glyph"]["max_height"] = value
        else:
            set_in(self.style, path, value)
        self.update_slider_label(key)
        self.schedule_render()

    def update_slider_label(self, key: str) -> None:
        value = round(self.slider_vars[key].get())
        self.slider_labels[key].configure(text=f"{value} %" if key == "opacity" else str(value))

    # ------------------------------------------------------------------ render
    def schedule_render(self) -> None:
        if self.render_after:
            self.win.after_cancel(self.render_after)
        self.render_after = self.win.after(40, self.render)

    def render(self) -> None:
        self.render_after = None
        try:
            big = render(self.mask, self.px(168), self.style)
        except (ValueError, KeyError, TypeError):
            return
        self.photos["big"] = ImageTk.PhotoImage(big)
        self.big.configure(image=self.photos["big"])
        for index, labels in enumerate(self.bars):
            for size, label in labels:
                key = f"{index}-{size}"
                self.photos[key] = ImageTk.PhotoImage(render(self.mask, self.px(size), self.style))
                label.configure(image=self.photos[key])

    # ------------------------------------------------------------------ guardar
    def save(self, as_new: bool) -> None:
        from tkinter import messagebox

        name = self.name_var.get().strip() or _("Mi estilo")
        style = copy.deepcopy(self.style)
        style["schema_version"] = style.get("schema_version", 1)
        style["name"] = name
        style["description"] = (style.get("description") if not as_new and self.editing_own
                                else _("Estilo propio basado en {name}.", name=self.original["name"]))
        style.pop("variant", None)  # la variante de un estilo propio es su nombre (no el texto traducido del estilo base)
        style["id"] = unique_style_id(name) if as_new else self.original["id"]
        try:
            saved = save_user_style(style)
        except (ValueError, OSError) as exc:
            messagebox.showerror(_("No se pudo guardar"), str(exc), parent=self.win)
            return
        self.win.destroy()
        self.on_saved(saved)

    def delete(self) -> None:
        from tkinter import messagebox

        if not messagebox.askyesno(_("Eliminar estilo"), _("¿Eliminar «{name}»? Se guarda una copia en backups\\styles.", name=self.original["name"]),
                                   parent=self.win):
            return
        try:
            delete_user_style(self.original["id"])
        except (ValueError, OSError) as exc:
            messagebox.showerror(_("No se pudo eliminar"), str(exc), parent=self.win)
            return
        self.win.destroy()
        if self.on_deleted:
            self.on_deleted(self.original["id"])
