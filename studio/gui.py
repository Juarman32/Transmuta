"""Interfaz de Transmuta.

Principios:
- El hilo de Tk nunca espera a PowerShell, a NumPy ni al disco de forma apreciable: todo va a hilos
  y vuelve por una cola que se vacía cada 60 ms.
- La vista previa se compone en memoria (máscara cacheada + compositor), así cambiar de estilo es
  inmediato. El ICO solo se escribe al exportar o aplicar.
- Elegir un estilo para mirar (`preview_style`) no cambia el estilo del watcher (`style`).
"""
from __future__ import annotations

import ctypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import time

from PIL import Image, ImageDraw, ImageTk

from engine import (
    CREATE_NO_WINDOW,
    compose_style_id,
    get_style,
    list_packs,
    list_palettes,
    split_style_id,
    with_tint,
    effective_style,
    windows_theme,
    apply_icon,
    create_store_shortcut,
    custom_icon,
    generate_icon,
    is_excluded,
    is_packaged,
    list_styles,
    load_apps,
    original_backup,
    pinned_links,
    pinned_links_for,
    read_config,
    refresh_icon_cache,
    render,
    restore_original,
    disable_startup,
    install_startup,
    scan_inventory,
    stop_watcher,
    set_excluded,
    list_snapshots,
    mask_override,
    restore_snapshot,
    set_mask_for_all,
    set_mask_override,
    snapshot_info,
    take_snapshot,
    store_pinned,
    taskband_text,
    update_config,
)
from paths import app_executable, app_script, data_root, ensure_data_dirs, legacy_root, resource_root
import i18n
from i18n import _
import tema
from tema import FONTS, PALETTE as P

MASK_LABELS = {
    "": "Auto",
    "silueta": "Silueta",
    "fondo-dominante": "Sin fondo",
    "claro": "Claro",
    "claro-neutro": "Claro neutro",
    "oscuro": "Oscuro",
    "oscuro-neutro": "Oscuro neutro",
    "contorno": "Contorno",
    "monograma": "Monograma",
    "propio": "Propio",
}


def mask_label(value: str) -> str:
    return _("Propio") if str(value).startswith("file:") else _(MASK_LABELS.get(value, value))
FILTERS = (("all", "Todas"), ("pinned", "Ancladas"), ("pending", "Pendientes"), ("games", "Juegos"))


def cli_command(*arguments: str) -> list[str]:
    if getattr(sys, "frozen", False):
        return [str(app_executable()), *arguments]
    return [sys.executable, str(app_script()), *arguments]


def safe_stem(name: str) -> str:
    return "".join(c if c.isalnum() or c in "._-" else "-" for c in name).strip("-") or "App"


def process_alive(pid: int) -> bool | None:
    """True/False en Windows; None si no se puede comprobar."""
    try:
        kernel32 = ctypes.windll.kernel32
    except AttributeError:
        return None
    handle = kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return None
        return code.value == 259  # STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def rounded_tile(size: int, fill: str, radius: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(image).rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=fill)
    return image


def fit(image: Image.Image, size: int) -> Image.Image:
    image = image.convert("RGBA")
    image.thumbnail((size, size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(image, ((size - image.width) // 2, (size - image.height) // 2))
    return canvas


def ico_frame(path: Path, size: int) -> Image.Image:
    """Elige el marco del ICO más cercano por arriba, como hace Explorer, y lo lleva al tamaño pedido."""
    with Image.open(path) as image:
        sizes = sorted(image.ico.sizes())
        best = next((item for item in sizes if item[0] >= size), sizes[-1])
        frame = image.ico.getimage(best).convert("RGBA")
    return frame if frame.width == size else frame.resize((size, size), Image.Resampling.LANCZOS)


class Tooltip:
    def __init__(self, widget, text: str, scale: float):
        import tkinter as tk
        self.tk, self.widget, self.text, self.scale = tk, widget, text, scale
        self.window = None
        self.after = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self.after = self.widget.after(450, self._show)

    def _cancel(self):
        if self.after:
            self.widget.after_cancel(self.after)
            self.after = None

    def _show(self):
        if self.window or not self.text:
            return
        x = self.widget.winfo_rootx() + round(8 * self.scale)
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + round(4 * self.scale)
        self.window = window = self.tk.Toplevel(self.widget)
        window.wm_overrideredirect(True)
        window.configure(bg=P["border"])
        label = self.tk.Label(window, text=self.text, bg=P["elevated"], fg=P["text"], font=FONTS["small"],
                              justify="left", wraplength=round(280 * self.scale),
                              padx=round(8 * self.scale), pady=round(5 * self.scale))
        label.pack(padx=1, pady=1)
        window.wm_geometry(f"+{x}+{y}")

    def _hide(self, _event=None):
        self._cancel()
        if self.window:
            self.window.destroy()
            self.window = None


class StudioGUI:
    def __init__(self, root, probe: bool = False, version: str = ""):
        import tkinter as tk
        from tkinter import ttk

        self.tk, self.ttk, self.root = tk, ttk, root
        self.version = version
        self.probe_mode = probe
        self.s = tema.scale_factor(root)
        tema.apply(root, self.s)

        from engine import migrate_legacy_data
        migrated = migrate_legacy_data()
        ensure_data_dirs()
        self.styles = list_styles()
        self.style_by_id = {style["id"]: style for style in self.styles}
        self.packs = list_packs()
        self.palettes = list_palettes()
        self.palette_by_id = {palette["id"]: palette for palette in self.palettes}
        self._style_cache: dict[str, dict] = {}
        self.apps: list[dict] = []
        self.app_by_id: dict[str, dict] = {}
        self.set_apps(load_apps())
        self.config = read_config()
        preview_style = split_style_id(self.config.get("preview_style") or self.config.get("style") or "")[0]
        self.preview_style_id = preview_style if preview_style in self.style_by_id else "mono-dark"
        palette = self.config.get("preview_palette", self.config.get("palette", ""))
        self.preview_palette = palette if palette in self.palette_by_id else ""
        self.palette_mode = self.config.get("preview_palette_mode", self.config.get("palette_mode", "auto"))
        self.pack_last_variant: dict[str, str] = {}
        # Silueta elegida en la galería: se mantiene al pasar a otro icono (como el pack y la paleta),
        # para ver cómo queda en todos. None = cada app con la suya.
        sticky = self.config.get("preview_mask")
        self.sticky_mask: str | None = sticky if isinstance(sticky, str) and not sticky.startswith("file:") else None
        saved_app = self.config.get("app")
        self.current_id = saved_app if saved_app in self.app_by_id else (self.apps[0]["Id"] if self.apps else "")

        # Estado
        self.events: queue.Queue = queue.Queue()
        self.action_busy = False
        self.preview_token = 0
        self.mask_cache: dict[tuple[str, str], dict] = {}
        self.pin_state: dict[str, dict] = {}
        self.neighbors: list[tuple[str, Image.Image]] = []
        self.thumbs: dict[str, object] = {}
        self.photos: dict[str, object] = {}
        self.last_preview = None
        self.last_custom_count = None
        self.watcher_alive = False
        self.gallery_mode = tk.StringVar(value="pack")
        self.palette_mode_var = tk.StringVar(value=self.palette_mode)
        self.filter_var = tk.StringVar(value="all")
        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value=_("Listo"))
        self.watcher_var = tk.StringVar(value=_("Comprobando watcher…"))
        self.watcher_detail_var = tk.StringVar(value="")
        self.autostart_var = tk.BooleanVar(value=bool(self.config.get("autostart", True)))
        self.excluded_var = tk.BooleanVar(value=False)
        self.follow_var = tk.BooleanVar(value=bool(self.config.get("follow_theme")))
        self.tray_var = tk.BooleanVar(value=bool(self.config.get("tray", True)))
        self.notify_var = tk.BooleanVar(value=bool(self.config.get("notifications", True)))
        self.confirm_var = tk.BooleanVar(value=bool(self.config.get("confirm_restyle", True)))
        self.language_var = tk.StringVar(value=self.config.get("language") or "auto")
        self.log_file = data_root() / "logs" / "studio.log"

        root.title("Transmuta")
        root.configure(bg=P["bg"])
        width = min(self.px(1260), root.winfo_screenwidth() - self.px(40))
        height = min(self.px(820), root.winfo_screenheight() - self.px(90))
        x = max(0, (root.winfo_screenwidth() - width) // 2)
        y = max(0, (root.winfo_screenheight() - height) // 3)
        root.geometry(f"{width}x{height}+{x}+{y}")
        root.minsize(min(self.px(1060), width), min(self.px(660), height))
        try:
            icon = resource_root() / "assets" / "studio.ico"
            if icon.is_file():
                root.iconbitmap(default=str(icon))
        except Exception:
            pass

        self.build_ui()
        self.bind_keys()
        tema.dark_title_bar(root)
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.populate_tree()
        self.update_app_header()
        self.update_actions()
        self.update_bar_style_label()
        self.sync_theme_controls()
        self.load_thumbnails()
        self.refresh_pins()
        self.request_preview()
        self.refresh_watcher()
        self.pump()
        if migrated:
            self.write_log(_("Ajustes importados de TaskbarMono Studio: {items}", items=", ".join(migrated)), "ok")
        self.write_log(_("Transmuta {version} · {count} aplicaciones · escala {scale} %", version=version, count=len(self.apps),
                         scale=round(self.s * 100)))
        if not self.apps and not probe:
            # Primera ejecución de un build limpio: no hay catálogo todavía.
            self.write_log(_("Primera ejecución: buscando las aplicaciones instaladas en este equipo…"))
            root.after(600, self.scan_apps)
        if probe:
            root.after(4500, self.write_probe)

    # ------------------------------------------------------------------ utilidades
    def px(self, value: float) -> int:
        return max(1, round(value * self.s))

    def set_apps(self, apps: list[dict]) -> None:
        self.apps = apps
        self.app_by_id = {app["Id"]: app for app in apps}

    def current_app(self) -> dict | None:
        return self.app_by_id.get(self.current_id)

    def preview_id(self) -> str:
        """Id compuesto de lo que se está mirando: variante + paleta + modo."""
        mode = self.palette_mode if self.palette_mode in ("dark", "light") else windows_theme()
        return compose_style_id(self.preview_style_id, self.preview_palette, mode)

    def style_for(self, style_id: str) -> dict:
        if style_id not in self._style_cache:
            self._style_cache[style_id] = get_style(style_id)
        return self._style_cache[style_id]

    def current_style(self) -> dict:
        return self.style_for(self.preview_id())

    def current_variant(self) -> dict:
        return self.style_by_id[self.preview_style_id]

    def current_pack(self) -> dict:
        pack_id = self.current_variant()["pack"]
        return next(pack for pack in self.packs if pack["id"] == pack_id)

    def current_override(self) -> str:
        """Silueta que se está mirando: la última elegida en la galería (se arrastra de un icono a otro);
        si no se ha elegido ninguna, la guardada para la app. Un símbolo importado (SVG/PNG) es solo de
        su app y siempre se respeta."""
        app = self.current_app()
        if not app:
            return ""
        own = mask_override(app["Name"], self.config)
        if self.sticky_mask is not None and not own.startswith("file:"):
            return self.sticky_mask
        return own

    def commit_override(self, app: dict, override: str) -> None:
        """Guarda para la app la silueta con la que se aplica (la usa también el watcher)."""
        if not override.startswith("file:") and override != mask_override(app["Name"], self.config):
            self.config = set_mask_override(app["Name"], override)

    def tooltip(self, widget, text: str):
        Tooltip(widget, text, self.s)
        return widget

    def section(self, parent, text: str, row: int, column: int = 0, columnspan: int = 1, pady=(0, 0)):
        label = self.ttk.Label(parent, text=text.upper(), style="Section.TLabel")
        label.grid(row=row, column=column, columnspan=columnspan, sticky="w", pady=pady)
        return label

    # ------------------------------------------------------------------ construcción
    def build_ui(self) -> None:
        tk, ttk, px = self.tk, self.ttk, self.px
        root = self.root
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        # Cabecera ----------------------------------------------------------
        header = ttk.Frame(root, padding=(px(20), px(14), px(20), px(10)))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(1, weight=1)
        logo_path = resource_root() / "assets" / "studio.png"
        if logo_path.is_file():
            logo = ImageTk.PhotoImage(fit(Image.open(logo_path), px(34)))
            self.photos["logo"] = logo
            tk.Label(header, image=logo, bg=P["bg"]).grid(row=0, column=0, rowspan=2, padx=(0, px(12)))
        ttk.Label(header, text="Transmuta", style="Title.TLabel").grid(row=0, column=1, sticky="w")
        ttk.Label(header, text=_("Transmuta los iconos de tu barra de tareas"), style="Muted.TLabel").grid(row=1, column=1, sticky="w")
        pill = tk.Frame(header, bg=P["panel"], highlightthickness=1, highlightbackground=P["border"])
        pill.grid(row=0, column=2, rowspan=2, sticky="e")
        gear = ttk.Button(header, text="⚙  " + _("Opciones"), style="Ghost.TButton", command=self.open_options)
        gear.grid(row=0, column=3, rowspan=2, sticky="e", padx=(px(8), 0))
        self.tooltip(gear, _("Idioma, inicio con Windows, bandeja, avisos y actualizaciones") + "  (Ctrl+,)")
        more = ttk.Button(header, text=_("Más") + "  ▾", style="Ghost.TButton", command=self.show_more_menu)
        more.grid(row=0, column=4, rowspan=2, sticky="e", padx=(px(8), 0))
        self.more_button = more
        self.more_menu = tk.Menu(root, tearoff=0, bg=P["elevated"], fg=P["text"], activebackground=P["selected"],
                                 activeforeground=P["text"], bd=0, font=FONTS["base"])
        self.more_menu.add_command(label=_("Editor de estilos…"), command=self.open_style_editor)
        self.more_menu.add_command(label=_("Importar símbolo para esta app…"), command=self.import_glyph)
        self.more_menu.add_separator()
        self.more_menu.add_command(label=_("Exportar pack…"), command=self.export_pack)
        self.more_menu.add_command(label=_("Importar pack…"), command=self.import_pack)
        self.more_menu.add_separator()
        self.more_menu.add_command(label=_("Abrir carpeta de datos"), command=lambda: self.open_path(data_root()))
        self.more_menu.add_command(label=_("Opciones…") + "  (Ctrl+,)", command=self.open_options)
        self.watcher_dot = tk.Canvas(pill, width=px(10), height=px(10), bg=P["panel"], highlightthickness=0)
        self.watcher_dot.pack(side="left", padx=(px(12), px(6)), pady=px(8))
        self.watcher_dot_item = self.watcher_dot.create_oval(1, 1, px(10) - 1, px(10) - 1, fill=P["faint"], outline="")
        tk.Label(pill, textvariable=self.watcher_var, bg=P["panel"], fg=P["text"], font=FONTS["small"]).pack(side="left", padx=(0, px(12)))
        self.tooltip(pill, _("El watcher vigila la carpeta de anclajes y aplica el estilo de la barra a cada app que anclas."))

        # Cuerpo: lista | vista previa | acciones -----------------------------
        body = ttk.Frame(root, padding=(px(20), 0, px(20), px(10)))
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        self.build_sidebar(body)
        self.build_main(body)
        self.build_rail(body)

        # Barra de estado ---------------------------------------------------
        footer = ttk.Frame(root, padding=(px(20), 0, px(20), px(12)))
        footer.grid(row=2, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, textvariable=self.status_var, style="Status.TLabel").grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(footer, mode="indeterminate", length=px(140))
        self.progress.grid(row=0, column=1, sticky="e", padx=(px(12), px(12)))
        self.progress.grid_remove()
        open_data = ttk.Button(footer, text=_("Carpeta de datos"), style="Link.TButton", command=lambda: self.open_path(data_root()))
        open_data.grid(row=0, column=2, sticky="e")
        self.tooltip(open_data, str(data_root()))
        update = ttk.Button(footer, text="↻ " + _("Buscar actualizaciones"), style="Link.TButton", command=self.check_updates)
        update.grid(row=0, column=3, sticky="e", padx=(px(8), 0))
        ttk.Label(footer, text=f"v{self.version}", style="Status.TLabel").grid(row=0, column=4, sticky="e", padx=(px(8), 0))

    def build_sidebar(self, body) -> None:
        tk, ttk, px = self.tk, self.ttk, self.px
        side = ttk.Frame(body, style="Panel.TFrame", padding=px(14))
        side.grid(row=0, column=0, sticky="nsw", padx=(0, px(12)))
        side.rowconfigure(3, weight=1)
        side.columnconfigure(0, weight=1)
        self.search_entry = ttk.Entry(side, textvariable=self.search_var, width=28, font=FONTS["base"])
        self.search_entry.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.search_placeholder(True)
        self.search_entry.bind("<FocusIn>", lambda _e: self.search_placeholder(False))
        self.search_entry.bind("<FocusOut>", lambda _e: self.search_placeholder(True))
        self.search_var.trace_add("write", lambda *_: self.populate_tree())

        seg = ttk.Frame(side, style="Panel.TFrame")
        seg.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(px(10), px(8)))
        self.filter_buttons = {}
        for index, (value, text) in enumerate([(key, _(label)) for key, label in FILTERS]):
            seg.columnconfigure(index, weight=1, uniform="seg")
            button = ttk.Radiobutton(seg, text=text, value=value, variable=self.filter_var, style="Seg.Toolbutton",
                                     command=self.populate_tree)
            button.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 1, 0))
            self.filter_buttons[value] = (button, text)

        self.count_var = tk.StringVar()
        ttk.Label(side, textvariable=self.count_var, style="PanelFaint.TLabel").grid(row=2, column=0, sticky="w", pady=(0, px(4)))

        self.tree = ttk.Treeview(side, style="Apps.Treeview", show="tree", columns=("state",), selectmode="browse")
        self.tree.column("#0", width=px(205), stretch=True)
        self.tree.column("state", width=px(34), anchor="center", stretch=False)
        self.tree.tag_configure("unpinned", foreground=P["muted"])
        self.tree.tag_configure("pinned", foreground=P["text"])
        self.tree.grid(row=3, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(side, orient="vertical", command=self.tree.yview)
        scroll.grid(row=3, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)

        legend = ttk.Label(side, text=_("✓ transmutada   ○ anclada   ⊘ excluida"), style="PanelFaint.TLabel")
        legend.grid(row=4, column=0, columnspan=2, sticky="w", pady=(px(8), px(6)))
        self.scan_button = ttk.Button(side, text=_("Escanear aplicaciones"), style="Ghost.TButton", command=self.scan_apps)
        self.scan_button.grid(row=5, column=0, columnspan=2, sticky="ew")
        self.tooltip(self.scan_button, _("Vuelve a inventariar las aplicaciones instaladas y extrae sus iconos (puede tardar un minuto)."))

    def build_main(self, body) -> None:
        tk, ttk, px = self.tk, self.ttk, self.px
        main = ttk.Frame(body, style="Panel.TFrame", padding=(px(20), px(16)))
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        self.main_frame = main

        # Título de la app seleccionada
        top = ttk.Frame(main, style="Panel.TFrame")
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)
        self.app_title = ttk.Label(top, text="", style="App.TLabel")
        self.app_title.grid(row=0, column=0, sticky="w")
        self.app_chip = ttk.Label(top, text="", style="PanelMuted.TLabel")
        self.app_chip.grid(row=0, column=1, sticky="e")
        self.app_meta = ttk.Label(top, text="", style="PanelMuted.TLabel")
        self.app_meta.grid(row=1, column=0, columnspan=2, sticky="w", pady=(px(2), 0))

        # Original → Resultado
        hero = ttk.Frame(main, style="Panel.TFrame")
        hero.grid(row=1, column=0, sticky="w", pady=(px(14), px(4)))
        self.hero_size = px(148)
        self.original_label = self.hero_card(hero, 0, _("Original"))
        tk.Label(hero, text="→", bg=P["panel"], fg=P["faint"], font=("Segoe UI", 18)).grid(row=1, column=1, padx=px(14))
        self.result_label = self.hero_card(hero, 2, _("Resultado"))

        # Galería: estilos o siluetas
        head = ttk.Frame(main, style="Panel.TFrame")
        head.grid(row=2, column=0, sticky="ew", pady=(px(14), px(8)))
        self.gallery_head = head
        head.bind("<Configure>", lambda _e: self.fit_gallery_head())
        tabs = (("pack", _("Packs de iconos")), ("variant", _("Variantes")), ("palette", _("Temas/Paletas")), ("mask", _("Silueta")))
        spacer, delete_col, hint_col, action_col = len(tabs), len(tabs) + 1, len(tabs) + 2, len(tabs) + 3
        head.columnconfigure(spacer, weight=1)
        for index, (value, text) in enumerate(tabs):
            ttk.Radiobutton(head, text=text, value=value, variable=self.gallery_mode, style="Seg.Toolbutton",
                            command=self.gallery_tab_changed).grid(row=0, column=index, padx=(0, 1))
        # Solo visible con una variante creada por el usuario (pestaña Variantes).
        self.delete_style_button = ttk.Button(head, text=_("Borrar estilo"), style="Danger.TButton", command=self.delete_current_style)
        self.delete_style_button.grid(row=0, column=delete_col, sticky="e", padx=(px(8), 0))
        self.delete_style_button.grid_remove()
        self.tooltip(self.delete_style_button, _("Borra esta variante propia. Se guarda una copia en backups\\styles."))
        self.gallery_hint = ttk.Label(head, text="", style="PanelMuted.TLabel")
        self.gallery_hint.grid(row=0, column=hint_col, sticky="e", padx=(px(12), 0))
        self.mode_frame = ttk.Frame(head, style="Panel.TFrame")
        self.mode_frame.grid(row=0, column=hint_col, sticky="e", padx=(px(8), 0))
        for index, (value, text) in enumerate((("dark", _("Oscuro")), ("light", _("Claro")), ("auto", _("Según Windows")))):
            ttk.Radiobutton(self.mode_frame, text=text, value=value, variable=self.palette_mode_var, style="Seg.Toolbutton",
                            command=self.palette_mode_changed).grid(row=0, column=index, padx=(0, 1))
        self.mode_frame.grid_remove()
        self.gallery_action = ttk.Button(head, text="", style="Ghost.TButton", command=self.gallery_action_clicked)
        self.gallery_action.grid(row=0, column=action_col, sticky="e", padx=(px(8), 0))
        # Una sola fila que se desplaza en horizontal: así la altura no cambia con el número de tarjetas.
        strip = ttk.Frame(main, style="Panel.TFrame")
        strip.grid(row=3, column=0, sticky="ew")
        strip.columnconfigure(0, weight=1)
        self.gallery_canvas = tk.Canvas(strip, bg=P["panel"], highlightthickness=0, bd=0, height=px(100))
        self.gallery_canvas.grid(row=0, column=0, sticky="ew")
        self.gallery = tk.Frame(self.gallery_canvas, bg=P["panel"])
        self.gallery_canvas.create_window(0, 0, window=self.gallery, anchor="nw")
        self.gallery_scroll = ttk.Scrollbar(strip, orient="horizontal", command=self.gallery_canvas.xview)
        self.gallery_scroll.grid(row=1, column=0, sticky="ew", pady=(px(2), 0))
        self.gallery_scroll.grid_remove()
        self.gallery_canvas.configure(xscrollcommand=self.gallery_scroll.set)
        self.gallery.bind("<Configure>", lambda _e: self.update_gallery_scroll())
        self.gallery_canvas.bind("<Configure>", lambda _e: self.update_gallery_scroll())
        self.gallery_canvas.bind("<MouseWheel>", self.gallery_wheel)
        self.gallery_desc = ttk.Label(main, text="", style="PanelMuted.TLabel")
        self.gallery_desc.grid(row=4, column=0, sticky="w", pady=(px(6), 0))

        # Contexto real
        self.section(main, _("En tu barra de tareas"), row=5, pady=(px(18), px(8)))
        context = ttk.Frame(main, style="Panel.TFrame")
        context.grid(row=6, column=0, sticky="w")
        bars = ttk.Frame(context, style="Panel.TFrame")
        bars.grid(row=0, column=0, sticky="nw")
        self.taskbar_dark = tk.Label(bars, bg=P["panel"], bd=0)
        self.taskbar_dark.grid(row=0, column=0, sticky="w")
        self.taskbar_light = tk.Label(bars, bg=P["panel"], bd=0)
        self.taskbar_light.grid(row=1, column=0, sticky="w", pady=(px(6), 0))
        sizes = tk.Frame(context, bg=P["elevated"], padx=px(12), pady=px(8))
        sizes.grid(row=0, column=1, sticky="nw", padx=(px(16), 0))
        self.size_labels = []
        # Con imagen, width/height de un Label van en píxeles; sin ella, en caracteres.
        self.photos["blank48"] = ImageTk.PhotoImage(Image.new("RGBA", (px(48), px(48)), (0, 0, 0, 0)))
        for index, size in enumerate((16, 24, 32, 48)):
            image = tk.Label(sizes, bg=P["elevated"], image=self.photos["blank48"], width=px(48), height=px(48))
            image.grid(row=0, column=index, padx=px(4), sticky="s")
            tk.Label(sizes, text=f"{size}", bg=P["elevated"], fg=P["faint"], font=FONTS["tiny"]).grid(row=1, column=index)
            self.size_labels.append((size, image))
        scale_text = _("Tamaños lógicos a tu escala ({scale} %)", scale=round(self.s * 100))
        ttk.Label(context, text=scale_text, style="PanelFaint.TLabel").grid(row=1, column=1, sticky="w", padx=(px(16), 0), pady=(px(4), 0))

    def hero_card(self, parent, column: int, title: str):
        tk, px = self.tk, self.px
        tk.Label(parent, text=title, bg=P["panel"], fg=P["muted"], font=FONTS["small"]).grid(row=0, column=column, sticky="w", pady=(0, px(6)))
        frame = tk.Frame(parent, bg=P["elevated"], width=self.hero_size + px(28), height=self.hero_size + px(28))
        frame.grid(row=1, column=column)
        frame.grid_propagate(False)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        label = tk.Label(frame, bg=P["elevated"], fg=P["faint"], font=FONTS["small"], text=_("Cargando…"))
        label.grid(row=0, column=0)
        return label

    def build_rail(self, body) -> None:
        tk, ttk, px = self.tk, self.ttk, self.px
        rail = ttk.Frame(body, style="Panel.TFrame", padding=px(16))
        rail.grid(row=0, column=2, sticky="nse", padx=(px(12), 0))
        rail.columnconfigure(0, weight=1)
        wrap = px(230)
        row = 0

        def rule():
            nonlocal row
            ttk.Frame(rail, style="Rule.TFrame", height=1).grid(row=row, column=0, sticky="ew", pady=px(12))
            row += 1

        def place(widget, **grid):
            nonlocal row
            widget.grid(row=row, column=0, **grid)
            row += 1
            return widget

        self.section(rail, _("Toda la barra"), row=row, pady=(0, px(6))); row += 1
        self.restyle_button = place(ttk.Button(rail, text=_("Aplicar este estilo a todos"), style="Hero.TButton",
                                               command=self.restyle_all), sticky="ew")
        self.tooltip(self.restyle_button, _("Aplica el pack, la paleta y la silueta que estás viendo a todos los anclajes no excluidos (Ctrl+Mayús+Intro)."))
        self.revert_button = place(ttk.Button(rail, text="↶  " + _("Revertir al estado anterior"), command=self.revert_last),
                                   sticky="ew", pady=(px(6), 0))
        self.tooltip(self.revert_button, _("Deshace el último cambio en la barra (aplicar, aplicar a todos o restaurar) (Ctrl+Z)."))
        self.bar_style_label = place(ttk.Label(rail, text="", style="PanelMuted.TLabel", wraplength=wrap, justify="left"),
                                     sticky="w", pady=(px(8), 0))

        rule()
        self.section(rail, _("Este anclaje"), row=row, pady=(0, px(8))); row += 1
        self.apply_button = place(ttk.Button(rail, text=_("Aplicar a la barra"), style="Accent.TButton", command=self.apply_selected), sticky="ew")
        self.tooltip(self.apply_button, _("Cambia el icono del acceso anclado (Ctrl+Intro). Siempre se guarda una copia del acceso."))
        self.restore_button = place(ttk.Button(rail, text=_("Restaurar icono original"), command=self.restore_selected), sticky="ew", pady=(px(6), 0))
        self.tooltip(self.restore_button, _("Vuelve al acceso anterior a Transmuta y excluye la app del watcher para que no lo vuelva a cambiar."))
        self.exclude_check = place(ttk.Checkbutton(rail, text=_("Excluir del watcher"), variable=self.excluded_var, command=self.toggle_excluded), sticky="w", pady=(px(8), 0))
        self.export_button = place(ttk.Button(rail, text=_("Exportar ICO / PNG…"), command=self.export_icon), sticky="ew", pady=(px(8), 0))
        self.tooltip(self.export_button, "Ctrl+E")

        rule()
        self.section(rail, _("Tema de Windows"), row=row, pady=(0, px(6))); row += 1
        follow = place(ttk.Checkbutton(rail, text=_("Seguir el tema de Windows"), variable=self.follow_var, command=self.toggle_follow_theme), sticky="w")
        self.tooltip(follow, _("Con tema oscuro usa un estilo y con tema claro otro. El watcher cambia la barra solo cuando cambias el tema."))
        self.theme_frame = place(ttk.Frame(rail, style="Panel.TFrame"), sticky="ew", pady=(px(4), 0))
        self.theme_frame.columnconfigure(1, weight=1)
        self.theme_combos = {}
        for index, (mode, text) in enumerate((("dark", _("Oscuro")), ("light", _("Claro")))):
            ttk.Label(self.theme_frame, text=text, style="PanelMuted.TLabel").grid(row=index, column=0, sticky="w", padx=(px(26), px(8)))
            combo = ttk.Combobox(self.theme_frame, state="readonly", width=16, font=FONTS["small"])
            combo.grid(row=index, column=1, sticky="ew", pady=px(2))
            combo.bind("<<ComboboxSelected>>", lambda _e, m=mode: self.theme_style_changed(m))
            self.theme_combos[mode] = combo

        rule()
        self.section(rail, _("Watcher"), row=row, pady=(0, px(6))); row += 1
        place(ttk.Label(rail, textvariable=self.watcher_detail_var, style="PanelMuted.TLabel", wraplength=wrap, justify="left"), sticky="w")
        controls = place(ttk.Frame(rail, style="Panel.TFrame"), sticky="ew", pady=(px(8), 0))
        controls.columnconfigure(0, weight=1)
        controls.columnconfigure(1, weight=1)
        self.watcher_button = ttk.Button(controls, text=_("Iniciar"), command=self.toggle_watcher)
        self.watcher_button.grid(row=0, column=0, sticky="ew", padx=(0, px(3)))
        refresh = ttk.Button(controls, text=_("Refrescar iconos"), command=self.refresh_windows_icons)
        refresh.grid(row=0, column=1, sticky="ew", padx=(px(3), 0))
        self.tooltip(refresh, _("Pide a Explorer que vuelva a leer los iconos (ie4uinit -show), sin reiniciarlo."))
        options = place(ttk.Button(rail, text="⚙  " + _("Inicio, bandeja y avisos…"), style="Link.TButton", command=self.open_options),
                        sticky="w", pady=(px(6), 0))
        self.tooltip(options, _("Idioma, inicio con Windows, bandeja, avisos y actualizaciones") + "  (Ctrl+,)")

        log_frame = ttk.Frame(rail, style="Panel.TFrame")
        log_frame.grid(row=row, column=0, sticky="nsew", pady=(px(12), 0))
        rail.rowconfigure(row, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(1, weight=1)
        head = ttk.Frame(log_frame, style="Panel.TFrame")
        head.grid(row=0, column=0, sticky="ew", pady=(0, px(6)))
        head.columnconfigure(0, weight=1)
        self.section(head, _("Actividad"), row=0)
        ttk.Button(head, text=_("Registro"), style="Ghost.TButton", command=self.open_logs).grid(row=0, column=1, sticky="e")
        self.log_text = tk.Text(log_frame, height=3, width=30, bg=P["bg"], fg=P["muted"], relief="flat", bd=0,
                                font=FONTS["small"], wrap="word", padx=px(8), pady=px(6),
                                highlightthickness=0, insertbackground=P["text"], cursor="arrow")
        self.log_text.grid(row=1, column=0, sticky="nsew")
        self.log_text.tag_configure("time", foreground=P["faint"])
        self.log_text.tag_configure("error", foreground=P["error"])
        self.log_text.tag_configure("ok", foreground=P["success"])
        self.log_text.configure(state="disabled")

    def bind_keys(self) -> None:
        root = self.root
        root.bind("<Control-f>", lambda _e: self.focus_search())
        root.bind("<Control-e>", lambda _e: self.export_icon())
        root.bind("<Control-Return>", lambda _e: self.apply_selected())
        root.bind("<Control-Shift-Return>", lambda _e: self.restyle_all())
        root.bind("<Control-z>", lambda _e: self.revert_last())
        root.bind("<F5>", lambda _e: self.refresh_pins())
        root.bind("<Control-comma>", lambda _e: self.open_options())
        for index in range(min(9, len(self.packs))):
            root.bind(f"<Control-Key-{index + 1}>", lambda _e, i=index: self.choose_pack(self.packs[i]["id"]))
        self.search_entry.bind("<Down>", lambda _e: self.move_selection(1))
        self.search_entry.bind("<Up>", lambda _e: self.move_selection(-1))
        self.search_entry.bind("<Return>", lambda _e: self.tree.focus_set())
        self.search_entry.bind("<Escape>", lambda _e: self.clear_search())

    # ------------------------------------------------------------------ búsqueda y lista
    @property
    def PLACEHOLDER(self) -> str:  # noqa: N802 - se usa como constante
        return _("Buscar aplicación…") + "  (Ctrl+F)"

    def search_placeholder(self, show: bool) -> None:
        text = self.search_var.get()
        if show and not text:
            self._placeholder_on = True
            self.search_var.set(self.PLACEHOLDER)
            self.search_entry.configure(foreground=P["faint"])
        elif not show and getattr(self, "_placeholder_on", False):
            self._placeholder_on = False
            self.search_var.set("")
            self.search_entry.configure(foreground=P["text"])

    def query(self) -> str:
        return "" if getattr(self, "_placeholder_on", False) else self.search_var.get().strip().lower()

    def focus_search(self) -> None:
        self.search_entry.focus_set()
        self.search_entry.select_range(0, "end")

    def clear_search(self) -> None:
        self.search_var.set("")
        self.tree.focus_set()

    def app_matches(self, app: dict, query: str, mode: str) -> bool:
        state = self.pin_state.get(app["Id"], {})
        if mode == "pinned" and not (state.get("links") or state.get("store_pin")):
            return False
        if mode == "pending" and not (state.get("links") and not state.get("custom") and not state.get("excluded")):
            return False
        if mode == "games" and app.get("Kind") != "game":
            return False
        if query and query not in app["Name"].lower() and query not in str(app.get("Publisher") or "").lower():
            return False
        return True

    def state_symbol(self, app_id: str) -> str:
        state = self.pin_state.get(app_id, {})
        if state.get("store_pin"):
            return "○"
        if not state.get("links"):
            return ""
        if state.get("excluded"):
            return "⊘"
        return "✓" if state.get("custom") else "○"

    def populate_tree(self) -> None:
        if not hasattr(self, "tree"):
            return
        query, mode = self.query(), self.filter_var.get()
        self.tree.delete(*self.tree.get_children())
        shown = 0
        for app in self.apps:
            if not self.app_matches(app, query, mode):
                continue
            pinned = bool(self.pin_state.get(app["Id"], {}).get("links"))
            options = {"text": "  " + app["Name"], "values": (self.state_symbol(app["Id"]),), "tags": ("pinned" if pinned else "unpinned",)}
            if app["Id"] in self.thumbs:
                options["image"] = self.thumbs[app["Id"]]
            self.tree.insert("", "end", iid=app["Id"], **options)
            shown += 1
        counts = {
            "all": len(self.apps),
            "pinned": sum(1 for state in self.pin_state.values() if state.get("links") or state.get("store_pin")),
            "pending": sum(1 for state in self.pin_state.values() if state.get("links") and not state.get("custom") and not state.get("excluded")),
            "games": sum(1 for app in self.apps if app.get("Kind") == "game"),
        }
        for value, (button, text) in self.filter_buttons.items():
            button.configure(text=f"{text} {counts[value]}" if self.pin_state or value in ("all", "games") else text)
        self.count_var.set(_("{shown} de {total} aplicaciones", shown=shown, total=len(self.apps)) if query or mode != "all"
                           else _("{total} aplicaciones", total=len(self.apps)))
        if self.current_id and self.tree.exists(self.current_id):
            self.tree.selection_set(self.current_id)
            self.tree.see(self.current_id)

    def move_selection(self, delta: int) -> str:
        items = self.tree.get_children()
        if not items:
            return "break"
        current = self.tree.selection()
        index = items.index(current[0]) + delta if current else 0
        index = max(0, min(len(items) - 1, index))
        self.tree.selection_set(items[index])
        self.tree.see(items[index])
        return "break"

    def on_tree_select(self, _event=None) -> None:
        selection = self.tree.selection()
        if selection and selection[0] != self.current_id:
            self.select_app(selection[0])

    def select_app(self, app_id: str) -> None:
        if app_id not in self.app_by_id:
            return
        self.current_id = app_id
        self.config = update_config(app=app_id)
        self.update_app_header()
        self.update_actions()
        self.request_preview()

    def load_thumbnails(self) -> None:
        apps = list(self.apps)
        size = self.px(20)

        def work():
            result = {}
            placeholder = rounded_tile(size, P["elevated"], max(2, size // 4))
            for app in apps:
                try:
                    result[app["Id"]] = fit(Image.open(app["OriginalPath"]), size) if app.get("OriginalPath") else placeholder
                except Exception:
                    result[app["Id"]] = placeholder
            return result

        def done(images):
            for app_id, image in images.items():
                self.thumbs[app_id] = ImageTk.PhotoImage(image)
                if self.tree.exists(app_id):
                    self.tree.item(app_id, image=self.thumbs[app_id])

        self.run_job(work, done)

    # ------------------------------------------------------------------ estado de anclajes
    def refresh_pins(self) -> None:
        apps = list(self.apps)
        icon_px = self.px(24)

        def work():
            config = read_config()
            state = {}
            owned = set()
            band = taskband_text()
            for app in apps:
                links = pinned_links_for(app)
                owned.update(link.name.lower() for link in links)
                state[app["Id"]] = {
                    "links": links,
                    "store_pin": not links and store_pinned(app, band),
                    "custom": any(custom_icon(link) is not None for link in links),
                    "excluded": any(is_excluded(link, config) for link in links),
                    "restorable": any(original_backup(link) is not None for link in links),
                }
            neighbors = []
            for link in pinned_links():
                icon = custom_icon(link)
                if icon is None:
                    continue
                try:
                    neighbors.append((link.name.lower(), ico_frame(icon, icon_px)))
                except Exception:
                    continue
            return state, neighbors, config

        def done(payload):
            self.pin_state, self.neighbors, self.config = payload
            self.populate_tree()
            self.update_app_header()
            self.update_actions()
            self.update_bar_style_label()
            if self.last_preview:
                self.render_taskbars()

        self.run_job(work, done)

    def update_app_header(self) -> None:
        app = self.current_app()
        if not app:
            self.app_title.configure(text=_("Sin aplicaciones"))
            return
        self.app_title.configure(text=app["Name"])
        state = self.pin_state.get(app["Id"], {})
        if state.get("store_pin"):
            chip, style = _("○ Anclada como app de la Store"), "Accent.TLabel"
        elif not state.get("links"):
            chip, style = _("No anclada"), "PanelMuted.TLabel"
        elif state.get("excluded"):
            chip, style = _("⊘ Excluida del watcher"), "Warning.TLabel"
        elif state.get("custom"):
            chip, style = _("✓ Transmutada"), "Success.TLabel"
        else:
            chip, style = _("○ Anclada, icono original"), "Accent.TLabel"
        self.app_chip.configure(text=chip, style=style)
        parts = [str(app.get("Publisher") or "").strip(), str(app.get("Version") or "").strip()]
        meta = " · ".join(part for part in parts if part)
        if self.last_preview and self.last_preview.get("app") == app["Id"]:
            info = self.last_preview.get("shown") or self.last_preview["mask"]
            method = mask_label(info["method"])
            score = info["metrics"].get("score")
            forced = _(" (elegida)") if self.current_override() else ""
            meta = " · ".join(filter(None, [meta, _("Silueta: {method}", method=method) + forced
                                                  + (_(" · legibilidad {score}", score=f"{score:.2f}") if isinstance(score, (int, float)) else "")]))
        self.app_meta.configure(text=meta or " ")

    def update_actions(self) -> None:
        app = self.current_app()
        state = self.pin_state.get(app["Id"], {}) if app else {}
        pinned = bool(state.get("links"))
        busy = self.action_busy

        def enable(widget, condition):
            widget.state(["!disabled"] if condition and not busy else ["disabled"])

        store = bool(app) and is_packaged(app) and not pinned
        if store:
            self.apply_button.configure(text=_("Crear acceso para anclar…"))
        else:
            self.apply_button.configure(text=_("Aplicar a la barra") if pinned or not self.pin_state else _("No está anclada"))
        enable(self.apply_button, pinned or store)
        enable(self.restore_button, pinned and state.get("custom") and state.get("restorable"))
        enable(self.exclude_check, pinned)
        enable(self.export_button, app is not None)
        enable(self.restyle_button, True)
        enable(self.revert_button, bool(list_snapshots()))
        enable(self.scan_button, True)
        enable(self.watcher_button, True)
        self.excluded_var.set(bool(state.get("excluded")))

    def update_bar_style_label(self) -> None:
        try:
            bar = get_style(effective_style(self.config))["name"]
        except ValueError:
            bar = self.config.get("style", "?")
        pinned = sum(1 for state in self.pin_state.values() if state.get("links"))
        excluded = sum(1 for state in self.pin_state.values() if state.get("excluded"))
        if self.config.get("follow_theme"):
            themes = self.config.get("theme_styles") or {}
            name = lambda sid: self.style_by_id.get(sid, {}).get("name", sid or "?")  # noqa: E731
            now = _("claro") if windows_theme() == "light" else _("oscuro")
            text = _("Sigue el tema de Windows (ahora {now}): {dark} / {light}.", now=now,
                     dark=name(themes.get("dark")), light=name(themes.get("light")))
        else:
            text = _("Estilo actual del watcher: {style}.", style=bar)
        if excluded:
            text += " " + (_("{count} excluida.", count=excluded) if excluded == 1 else _("{count} excluidas.", count=excluded))
        self.bar_style_label.configure(text=text)
        same = effective_style(self.config) == self.preview_id() and (
            self.sticky_mask is None or self.sticky_mask == self.config.get("mask_default"))
        current = self.current_style()["name"]
        if same:
            label = _("Reaplicar a todos")
        elif self.config.get("follow_theme"):
            label = _("Aplicar «{name}» con tema {mode}", name=current,
                      mode=_("claro") if windows_theme() == "light" else _("oscuro"))
        else:
            label = _("Aplicar «{name}» a todos", name=current)
        self.restyle_button.configure(text="✦  " + label)
        snapshots = list_snapshots()
        if snapshots:
            info = snapshot_info(snapshots[0])
            when = str(info.get("time", ""))[11:16]
            self.revert_button.configure(text="↶  " + _("Revertir ({what}, {time})", what=info.get("reason") or "—", time=when))
        else:
            self.revert_button.configure(text="↶  " + _("Revertir al estado anterior"))

    # ------------------------------------------------------------------ vista previa
    def gallery_specs(self, mode: str) -> list[tuple[str, dict]]:
        """Qué miniaturas necesita la pestaña: (valor, estilo resuelto)."""
        mode_name = self.palette_mode if self.palette_mode in ("dark", "light") else windows_theme()
        if mode == "pack":
            specs = []
            for pack in self.packs:
                variant = self.pack_last_variant.get(pack["id"]) or pack["default"]["id"]
                if pack["id"] == self.current_variant()["pack"]:
                    variant = self.preview_style_id
                specs.append((pack["id"], self.style_for(compose_style_id(variant, self.preview_palette, mode_name))))
            return specs
        if mode == "variant":
            return [(style["id"], self.style_for(compose_style_id(style["id"], self.preview_palette, mode_name)))
                    for style in self.current_pack()["variants"]]
        if mode == "palette":
            return [("", self.style_for(self.preview_style_id))] + [
                (palette["id"], self.style_for(compose_style_id(self.preview_style_id, palette["id"], mode_name)))
                for palette in self.palettes]
        return []

    def gallery_tab_changed(self) -> None:
        self.render_gallery()

    def choose_pack(self, pack_id: str) -> None:
        pack = next((item for item in self.packs if item["id"] == pack_id), None)
        if pack:
            self.choose_style(self.pack_last_variant.get(pack_id) or pack["default"]["id"])

    def choose_style(self, style_id: str) -> None:
        if style_id == self.preview_style_id or style_id not in self.style_by_id:
            return
        self.preview_style_id = style_id
        self.pack_last_variant[self.style_by_id[style_id]["pack"]] = style_id
        self.config = update_config(preview_style=style_id)
        self.update_bar_style_label()
        self.request_preview()

    def choose_palette(self, palette_id: str) -> None:
        if palette_id == self.preview_palette:
            return
        self.preview_palette = palette_id
        self.config = update_config(preview_palette=palette_id)
        self.update_bar_style_label()
        self.request_preview()

    def palette_mode_changed(self) -> None:
        self.palette_mode = self.palette_mode_var.get()
        self.config = update_config(preview_palette_mode=self.palette_mode)
        self.update_bar_style_label()
        self.request_preview()

    def choose_mask(self, method: str) -> None:
        app = self.current_app()
        if not app or method == self.current_override():
            return
        self.sticky_mask = method
        self.config = set_mask_override(app["Name"], method)
        self.config = update_config(preview_mask=method)
        self.write_log(_("Silueta de {app}: {mask}", app=app["Name"], mask=mask_label(method)) + (_(" (aplica para verla en la barra)") if self.pin_state.get(app['Id'], {}).get('links') else ""))
        self.update_bar_style_label()
        self.request_preview()

    def request_preview(self) -> None:
        """Agrupa peticiones seguidas (p. ej. al recorrer la lista con las flechas)."""
        if getattr(self, "_preview_after", None):
            self.root.after_cancel(self._preview_after)
        self._preview_after = self.root.after(90, self._start_preview)

    def _start_preview(self) -> None:
        self._preview_after = None
        app = self.current_app()
        if not app:
            return
        self.preview_token += 1
        token = self.preview_token
        style = self.current_style()
        gallery_mode = self.gallery_mode.get()
        gallery_specs = self.gallery_specs(gallery_mode)
        override = self.current_override()
        key = (app["Id"], override)
        cached = self.mask_cache.get(key)
        hero, card, small = self.hero_size, self.px(60), self.px(44)
        sizes = [(size, self.px(size)) for size, _label in self.size_labels]

        def work():
            from mask_engine import candidate_masks, choose_mask, monogram, preferred_mask

            info = cached
            if info is None:
                mask, method, metrics = choose_mask({"Name": app["Name"], "OriginalPng": app.get("OriginalPath", ""), "MaskOverride": override})
                candidates, detail = {}, 0.0
                if app.get("OriginalPath"):
                    try:
                        candidates, _stats = candidate_masks(Path(app["OriginalPath"]))
                        detail = float(_stats.get("detail", 0.0))
                    except Exception:
                        candidates = {}
                    # Oculta candidatos casi vacíos: a 32 px no dejan nada legible.
                    candidates = {name: item for name, item in candidates.items()
                                  if name == override or item.resize((32, 32)).point(lambda v: 255 if v > 64 else 0).histogram()[255] >= 12}
                candidates["monograma"] = monogram(app["Name"])
                if override:
                    auto_mask, auto_method, _metrics = choose_mask({"Name": app["Name"], "OriginalPng": app.get("OriginalPath", "")})
                else:
                    auto_mask, auto_method = mask, method
                from renderers import app_tint
                tint = app_tint(app["OriginalPath"]) if app.get("OriginalPath") else None
                info = {"mask": mask, "method": method, "metrics": metrics, "candidates": candidates,
                        "auto_mask": auto_mask, "auto_method": auto_method, "tint": tint, "detail": detail}
            tinted = with_tint(style, app.get("OriginalPath", ""), info["tint"], source=not override)

            def mask_for(item):
                """Algunos packs prefieren otra silueta (Línea → claro-neutro) si la app la tiene legible."""
                if not override and item.get("mask_preference"):
                    chosen = preferred_mask(info["candidates"], info.get("detail", 0.0), item["mask_preference"])
                    if chosen:
                        return chosen
                return None

            own = mask_for(style)
            main_mask = own[0] if own else info["mask"]
            shown = {"method": own[1], "metrics": own[2]} if own else {"method": info["method"], "metrics": info["metrics"]}
            auto_mask, auto_method = (own[0], own[1]) if own else (info["auto_mask"], info["auto_method"])
            original = None
            if app.get("OriginalPath"):
                try:
                    original = fit(Image.open(app["OriginalPath"]), hero)
                except Exception:
                    original = None
            return {
                "token": token,
                "key": key,
                "app": app["Id"],
                "style": style["id"],
                "mask": info,
                "original": original,
                "result": render(main_mask, hero, tinted),
                "shown": shown,
                "auto_method": auto_method,
                "gallery_mode": gallery_mode,
                "gallery": [(value, render((mask_for(item) or (info["mask"],))[0], card,
                                           with_tint(item, app.get("OriginalPath", ""), info["tint"], source=not override)))
                            for value, item in gallery_specs],
                "auto": render(auto_mask, small, tinted),
                "custom": render(info["mask"], small, tinted) if override.startswith("file:") else None,
                "masks": [(name, render(candidate, small, tinted)) for name, candidate in info["candidates"].items()],
                "sizes": [(size, render(main_mask, physical, tinted)) for size, physical in sizes],
            }

        self.run_job(work, self.show_preview, on_error=lambda exc: self.report_error(exc, _("Vista previa")))

    def show_preview(self, data: dict) -> None:
        self.mask_cache[data["key"]] = data["mask"]
        if data["token"] != self.preview_token:
            return
        self.last_preview = data
        if data["original"] is not None:
            self.photos["original"] = ImageTk.PhotoImage(data["original"])
            self.original_label.configure(image=self.photos["original"], text="")
        else:
            self.photos.pop("original", None)
            self.original_label.configure(image="", text=_("Sin icono original\n(se usa monograma)"))
        self.photos["result"] = ImageTk.PhotoImage(data["result"])
        self.result_label.configure(image=self.photos["result"])
        for (size, label), (_size, image) in zip(self.size_labels, data["sizes"]):
            self.photos[f"size-{size}"] = ImageTk.PhotoImage(image)
            label.configure(image=self.photos[f"size-{size}"], width=self.px(48), height=self.px(48))
        self.render_gallery()
        self.render_taskbars()
        self.update_app_header()
        if not self.action_busy:
            self.status_var.set(f"{self.current_app()['Name']} · {self.current_style()['name']}")

    def render_gallery(self) -> None:
        tk, px = self.tk, self.px
        for child in self.gallery.winfo_children():
            child.destroy()
        data = self.last_preview
        if not data:
            return
        mode = self.gallery_mode.get()
        card = data["gallery"][0][1].width if data["gallery"] else self.px(60)
        self.mode_frame.grid_remove()
        self.gallery_hint.grid()
        if mode == "variant" and not self.current_variant().get("_builtin", True):
            self.delete_style_button.grid()
        else:
            self.delete_style_button.grid_remove()
        if mode in ("pack", "variant", "palette") and data.get("gallery_mode") != mode:
            self.request_preview()  # esta pestaña necesita otras miniaturas
            return
        images = dict(data["gallery"])
        badges = self.bar_styles()
        if mode == "pack":
            current = self.current_variant()["pack"]
            bar_pack = self.style_by_id.get(split_style_id(self.config.get("style", ""))[0], {}).get("pack")
            items = [(pack["id"], pack["name"], images[pack["id"]], pack["id"] == current, _("Barra") if pack["id"] == bar_pack else "")
                     for pack in self.packs if pack["id"] in images]
            command = self.choose_pack
            columns = 8 if len(items) <= 8 else 6
            self.gallery_hint.configure(text=_("Ctrl+1…{count} para cambiar", count=min(9, len(self.packs))))
            self.gallery_action.configure(text="")
            self.gallery_action.grid_remove()
            self.gallery_desc.configure(text=f"{self.current_pack()['name']}: {self.current_variant().get('description', '')}")
        elif mode == "variant":
            pack = self.current_pack()
            items = [(style["id"], style.get("variant", style["name"]), images[style["id"]], style["id"] == self.preview_style_id,
                      badges.get(style["id"], "") or ("" if style.get("_builtin") else _("Propio")))
                     for style in pack["variants"] if style["id"] in images]
            editable = self.current_variant().get("renderer", "mono") == "mono"
            if pack["id"] == "mono":
                items.append(("__new__", _("Nuevo…"), self.plus_image(card), False, ""))
            command = lambda value: self.open_style_editor(new=True) if value == "__new__" else self.choose_style(value)  # noqa: E731
            columns = 6
            self.gallery_hint.configure(text=_("Pack {name}", name=pack["name"]))
            if editable:
                self.gallery_action.grid()
                self.gallery_action.configure(text=_("Editar…") if not self.current_variant().get("_builtin") else _("Personalizar…"))
            else:
                self.gallery_action.grid_remove()
            self.gallery_desc.configure(text=self.current_variant().get("description", ""))
        elif mode == "palette":
            self.gallery_hint.grid_remove()
            self.mode_frame.grid()
            self.gallery_action.grid_remove()
            bar_palette = self.config.get("palette", "")
            items = [("", _("Original"), images.get(""), self.preview_palette == "", _("Barra") if bar_palette == "" else _("Del pack"))]
            items += [(palette["id"], palette["name"], images[palette["id"]], palette["id"] == self.preview_palette,
                       _("Barra") if palette["id"] == bar_palette else palette.get("source", ""))
                      for palette in self.palettes if palette["id"] in images]
            command = self.choose_palette
            columns = 5
            palette = self.palette_by_id.get(self.preview_palette)
            self.gallery_desc.configure(text=(f"{palette['name']}: {palette.get('description', '')} " + _("Se aplica a cualquier pack.")
                                              if palette else _("Colores originales del pack. Elige un tema para recolorear cualquier pack.")))
        else:
            self.gallery_action.grid()
            override = self.current_override()
            auto_method = data.get("auto_method") or data["mask"]["auto_method"]
            items = [("", _("Auto"), data["auto"], override == "", mask_label(auto_method))]
            if data.get("custom") is not None:
                items.append((override, _("Propio"), data["custom"], True, Path(override[5:]).suffix.lstrip(".").upper()))
            items += [(name, mask_label(name), image, override == name, "") for name, image in data["masks"]]
            items.append(("__import__", _("Importar…"), self.plus_image(data["auto"].width), False, "SVG / PNG"))
            command = lambda value: self.import_glyph() if value == "__import__" else self.choose_mask(value)  # noqa: E731
            columns = 6
            self.gallery_hint.configure(text=_("Elige la interpretación más legible"))
            self.gallery_action.configure(text=_("Importar símbolo…"))
            self.gallery_desc.configure(text=_("Auto elige la silueta más legible a 32 px. Tu elección se mantiene al pasar a otro icono, para ver cómo queda en todos; cada app la guarda al aplicarla. Un SVG/PNG importado es solo de su app."))

        for index, (value, title, image, selected, badge) in enumerate(items):
            self.gallery_card(0, index, value, title, image, selected, badge, command)
        del columns
        self.gallery.update_idletasks()
        self.update_gallery_scroll()
        self.root.after_idle(self.fit_gallery_head)
        selected_index = next((index for index, item in enumerate(items) if item[3]), 0)
        self.root.after_idle(lambda: self.scroll_to_selected(selected_index, len(items)))

    def fit_gallery_head(self) -> None:
        """Si la fila de pestañas no cabe, se oculta primero el texto de ayuda: los botones siempre visibles."""
        if self.gallery_mode.get() == "palette":
            return
        head = self.gallery_head
        self.gallery_hint.grid()
        head.update_idletasks()
        if head.winfo_reqwidth() > head.winfo_width() > 1:
            self.gallery_hint.grid_remove()

    def update_gallery_scroll(self) -> None:
        canvas = self.gallery_canvas
        content_width, content_height = self.gallery.winfo_reqwidth(), self.gallery.winfo_reqheight()
        canvas.configure(scrollregion=(0, 0, content_width, content_height), height=content_height)
        if content_width > canvas.winfo_width() > 1:
            self.gallery_scroll.grid()
        else:
            self.gallery_scroll.grid_remove()
            canvas.xview_moveto(0)

    def gallery_wheel(self, event) -> str:
        if self.gallery.winfo_reqwidth() > self.gallery_canvas.winfo_width():
            self.gallery_canvas.xview_scroll(-1 if event.delta > 0 else 1, "units")
        return "break"

    def scroll_to_selected(self, index: int, count: int) -> None:
        """Lleva la tarjeta elegida a la vista si la fila es más ancha que el panel."""
        if count and self.gallery.winfo_reqwidth() > self.gallery_canvas.winfo_width() > 1:
            self.gallery_canvas.xview_moveto(max(0.0, (index - 1) / count))

    def gallery_card(self, row, column, value, title, image, selected, badge, command) -> None:
        tk, px = self.tk, self.px
        border = P["accent"] if selected else P["elevated"]
        card = tk.Frame(self.gallery, bg=P["elevated"], highlightthickness=px(2), highlightbackground=border,
                        highlightcolor=border, cursor="hand2", padx=px(8), pady=px(6))
        card.grid(row=row, column=column, padx=(0, px(8)), pady=(0, px(8)), sticky="n")
        photo = ImageTk.PhotoImage(image)
        self.photos[f"card-{row}-{column}"] = photo
        visual = tk.Label(card, image=photo, bg=P["elevated"])
        visual.pack()
        caption = tk.Label(card, text=title, bg=P["elevated"], fg=P["text"] if selected else P["muted"], font=FONTS["small"])
        caption.pack(pady=(px(4), 0))
        widgets = [card, visual, caption]
        if badge:
            note = tk.Label(card, text=badge, bg=P["elevated"], fg=P["accent"] if selected else P["faint"], font=FONTS["tiny"])
            note.pack()
            widgets.append(note)

        def enter(_e):
            if not selected:
                card.configure(highlightbackground=P["hover"])

        def leave(_e):
            card.configure(highlightbackground=border)

        for widget in widgets:
            widget.bind("<MouseWheel>", self.gallery_wheel)
            widget.bind("<Button-1>", lambda _e, v=value: command(v))
            widget.bind("<Enter>", enter)
            widget.bind("<Leave>", leave)

    def render_taskbars(self) -> None:
        data = self.last_preview
        app = self.current_app()
        if not data or not app:
            return
        own = {link.name.lower() for link in self.pin_state.get(app["Id"], {}).get("links", [])}
        others = [image for name, image in self.neighbors if name not in own][:4]
        icon_px = self.px(24)
        selected = data["sizes"][1][1] if data["sizes"][1][1].width == icon_px else data["result"].resize((icon_px, icon_px), Image.Resampling.LANCZOS)
        for label, dark in ((self.taskbar_dark, True), (self.taskbar_light, False)):
            image = self.compose_taskbar(others, selected, dark)
            key = "taskbar-dark" if dark else "taskbar-light"
            self.photos[key] = ImageTk.PhotoImage(image)
            label.configure(image=self.photos[key])

    def compose_taskbar(self, others: list[Image.Image], selected: Image.Image, dark: bool) -> Image.Image:
        """Barra de Windows 11 simplificada: botones de 40 px lógicos, icono de 24 px e indicador."""
        px = self.px
        slot, height, icon = px(44), px(48), px(24)
        insert = min(3, len(others))
        icons = others[:insert] + [selected] + others[insert:]
        width = slot * max(len(icons), 1) + px(16)
        background = P["taskbar_dark"] if dark else P["taskbar_light"]
        bar = Image.new("RGBA", (width, height), background)
        draw = ImageDraw.Draw(bar)
        for index, image in enumerate(icons):
            x = px(8) + index * slot
            if index == insert:
                tile = (x + px(2), px(4), x + slot - px(2), height - px(4))
                draw.rounded_rectangle(tile, radius=px(4), fill="#2D2D2D" if dark else "#FFFFFF")
                indicator = px(16)
                center = x + slot // 2
                draw.rounded_rectangle((center - indicator // 2, height - px(6), center + indicator // 2, height - px(3)),
                                       radius=px(2), fill=P["accent"])
            bar.alpha_composite(image, (x + (slot - icon) // 2, (height - icon) // 2))
        return bar

    # ------------------------------------------------------------------ menú, estilos propios, tema
    def show_more_menu(self) -> None:
        button = self.more_button
        try:
            self.more_menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
        finally:
            self.more_menu.grab_release()

    def plus_image(self, size: int) -> Image.Image:
        image = rounded_tile(size, P["panel"], max(3, size // 5))
        draw = ImageDraw.Draw(image)
        center, arm, width = size // 2, size // 5, max(2, size // 20)
        draw.line((center - arm, center, center + arm, center), fill=P["muted"], width=width)
        draw.line((center, center - arm, center, center + arm), fill=P["muted"], width=width)
        return image

    def bar_styles(self) -> dict[str, str]:
        """Etiquetas para las tarjetas: qué estilo usa la barra (o cada tema)."""
        if self.config.get("follow_theme"):
            badges: dict[str, str] = {}
            for mode, text in (("dark", _("Oscuro")), ("light", _("Claro"))):
                sid = (self.config.get("theme_styles") or {}).get(mode)
                if sid:
                    badges[sid] = f"{badges[sid]} + {text}" if sid in badges else text
            return badges
        return {self.config.get("style", ""): _("Barra")}

    def gallery_action_clicked(self) -> None:
        if self.gallery_mode.get() == "style":
            self.open_style_editor()
        else:
            self.import_glyph()

    def current_mask(self):
        data = self.last_preview
        if data and data.get("app") == self.current_id:
            return data["mask"]["mask"]
        from mask_engine import monogram
        return monogram(self.current_app()["Name"] if self.current_app() else "TM")

    def open_style_editor(self, new: bool = False) -> None:
        from style_editor import StyleEditor

        base = self.current_variant()
        if base.get("renderer", "mono") != "mono":
            if not new:
                self.status_var.set(_("El editor personaliza el pack Mono. Para recolorear este pack usa Temas/Paletas."))
                return
            base = self.style_by_id["mono-dark"]
        if new:
            base = dict(base)
            base["_builtin"] = True  # un estilo nuevo siempre se guarda como copia
        StyleEditor(self, base, self.current_mask(), on_saved=self.style_saved, on_deleted=self.style_deleted)

    def reload_styles(self) -> None:
        self.styles = list_styles()
        self.style_by_id = {style["id"]: style for style in self.styles}
        for index in range(9):
            self.root.unbind(f"<Control-Key-{index + 1}>")
        self.packs = list_packs()
        self._style_cache.clear()
        for index in range(min(9, len(self.packs))):
            self.root.bind(f"<Control-Key-{index + 1}>", lambda _e, i=index: self.choose_pack(self.packs[i]["id"]))
        self.sync_theme_controls()

    def style_saved(self, style: dict) -> None:
        self.reload_styles()
        self.write_log(_("Estilo guardado: {name}", name=style["name"]), "ok")
        self.preview_style_id = "mono-dark" if style["id"] != "mono-dark" else ""
        self.gallery_mode.set("variant")
        self.choose_style(style["id"])
        if style["id"] in (self.config.get("style"), *(self.config.get("theme_styles") or {}).values()):
            self.status_var.set(_("Estilo guardado. Pulsa «Reaplicar a todos» para actualizar la barra."))

    def delete_current_style(self) -> None:
        from tkinter import messagebox
        from engine import delete_user_style

        style = self.current_variant()
        if style.get("_builtin", True) or self.action_busy:
            return
        if not messagebox.askyesno(_("Borrar estilo"),
                                   _("¿Borrar «{name}»?\n\nSe guarda una copia en backups\\styles por si quieres recuperarlo.", name=style["name"]),
                                   icon="warning", parent=self.root):
            return
        try:
            delete_user_style(style["id"])
        except (ValueError, OSError) as exc:
            self.report_error(exc, _("Borrar estilo"))
            return
        self.style_deleted(style["id"])

    def style_deleted(self, style_id: str) -> None:
        self.reload_styles()
        self.write_log(_("Estilo eliminado: {name}", name=style_id))
        if self.config.get("style") == style_id:
            self.config = update_config(style="mono-dark")
        themes = dict(self.config.get("theme_styles") or {})
        if style_id in themes.values():
            fallback_themes = {"dark": "mono-dark", "light": "mono-light"}
            self.config = update_config(theme_styles={mode: (fallback_themes.get(mode, "mono-dark") if value == style_id else value)
                                                      for mode, value in themes.items()})
        self.preview_style_id = "mono-dark"
        fallback = split_style_id(self.config.get("style", "mono-dark"))[0]
        self.preview_style_id = "" if fallback != "mono-dark" else "outline"
        self.choose_style(fallback if fallback in self.style_by_id else "mono-dark")

    def sync_theme_controls(self) -> None:
        names = [style["name"] for style in self.styles]
        themes = self.config.get("theme_styles") or {}
        for mode, combo in self.theme_combos.items():
            combo.configure(values=names)
            style = self.style_by_id.get(themes.get(mode, ""))
            combo.set(style["name"] if style else "")
            combo.state(["!disabled"] if self.follow_var.get() else ["disabled"])

    def toggle_follow_theme(self) -> None:
        enabled = self.follow_var.get()
        themes = dict(self.config.get("theme_styles") or {})
        themes.setdefault("dark", "mono-dark")
        themes.setdefault("light", "mono-light")
        self.config = update_config(follow_theme=enabled, theme_styles=themes)
        self.sync_theme_controls()
        self.update_bar_style_label()
        self.render_gallery()
        mode = _("claro") if windows_theme() == "light" else _("oscuro")
        self.write_log(_("Seguir tema de Windows: {state} (ahora {mode})", state=_("sí") if enabled else _("no"), mode=mode))
        if enabled:
            name = self.style_by_id.get(effective_style(self.config), {}).get("name", "?")
            self.status_var.set(_("El watcher pondrá «{name}» en la barra en unos segundos", name=name))

    def theme_style_changed(self, mode: str) -> None:
        name = self.theme_combos[mode].get()
        style = next((item for item in self.styles if item["name"] == name), None)
        if not style:
            return
        themes = dict(self.config.get("theme_styles") or {})
        themes[mode] = style["id"]
        self.config = update_config(theme_styles=themes)
        self.update_bar_style_label()
        self.render_gallery()
        self.write_log(_("Tema {mode}: {name}", mode=_("claro") if mode == "light" else _("oscuro"), name=style["name"]))

    def toggle_tray(self) -> None:
        self.config = update_config(tray=self.tray_var.get())
        if self.watcher_alive:
            self.write_log(_("Reiniciando el watcher para mostrar el icono de la bandeja") if self.tray_var.get()
                           else _("Reiniciando el watcher para quitar el icono de la bandeja"))
            self.restart_watcher()

    def toggle_notifications(self) -> None:
        self.config = update_config(notifications=self.notify_var.get())
        self.write_log(_("Avisos activados") if self.notify_var.get() else _("Avisos desactivados"))

    def language_changed(self, parent=None) -> None:
        from tkinter import messagebox

        preference = self.language_var.get()
        if preference == (self.config.get("language") or "auto"):
            return
        self.config = update_config(language=preference)
        language = i18n.resolve(preference)
        if language == i18n.current():
            return
        # La pregunta va ya en el idioma nuevo: es el que la persona acaba de elegir.
        restart = messagebox.askyesno(i18n.translate("Idioma", language),
                                      i18n.translate("Transmuta se reiniciará para cambiar el idioma. ¿Reiniciar ahora?", language),
                                      parent=parent or self.root)
        if not restart:
            self.write_log(_("El idioma cambiará la próxima vez que abras Transmuta."))
            return
        if self.action_busy:
            self.status_var.set(_("Ya hay una tarea en curso"))
            return
        try:
            subprocess.Popen(cli_command(), close_fds=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                             if not getattr(sys, "frozen", False) else 0)
        except OSError as exc:
            self.report_error(exc, _("Idioma"))
            return
        self.root.destroy()

    # ------------------------------------------------------------------ opciones y actualizaciones
    def open_options(self) -> None:
        from options import OptionsDialog

        existing = getattr(self, "options_dialog", None)
        if existing is not None:
            try:
                if existing.win.winfo_exists():
                    existing.win.lift()
                    return
            except Exception:  # noqa: BLE001 - la ventana ya no existe
                pass
        self.options_dialog = OptionsDialog(self)

    def data_folder(self) -> Path:
        return data_root()

    def toggle_confirm_restyle(self) -> None:
        self.config = update_config(confirm_restyle=self.confirm_var.get())

    def check_updates(self) -> None:
        """Placeholder: abre la página de releases si está configurada; si no, lo dice."""
        from tkinter import messagebox
        import updates

        latest = None
        try:
            latest = updates.latest_version()
        except Exception as exc:  # noqa: BLE001 - sin red, sin repositorio...
            self.write_log(_("No se pudo comprobar si hay actualizaciones: {error}", error=exc), "error")
        if latest and updates.is_newer(latest, self.version):
            if messagebox.askyesno(_("Actualizaciones"), _("Hay una versión nueva: {version}. ¿Abrir la página de descarga?", version=latest),
                                   parent=self.root) and updates.RELEASES_URL:
                import webbrowser
                webbrowser.open(updates.RELEASES_URL)
            return
        if latest:
            self.status_var.set(_("Tienes la última versión ({version})", version=self.version))
            return
        if updates.RELEASES_URL:
            import webbrowser
            webbrowser.open(updates.RELEASES_URL)
            self.status_var.set(_("Abriendo la página de versiones…"))
            return
        messagebox.showinfo(_("Actualizaciones"),
                            _("La búsqueda de actualizaciones llegará pronto.\n\nDe momento, descarga la última versión "
                              "desde la página del proyecto. Tus ajustes se conservan al actualizar."),
                            parent=self.root)

    # ------------------------------------------------------------------ símbolos propios y packs
    def import_glyph(self) -> None:
        from tkinter import filedialog

        app = self.current_app()
        if not app or self.action_busy:
            return
        path = filedialog.askopenfilename(
            parent=self.root,
            title=_("Símbolo para {app}", app=app["Name"]),
            filetypes=[(_("Símbolos"), "*.svg *.png *.ico *.jpg *.jpeg *.bmp *.webp"), ("SVG", "*.svg"), (_("Imágenes"), "*.png *.ico *.jpg *.jpeg *.bmp *.webp")],
        )
        if not path:
            return
        source = Path(path)

        def work():
            from mask_engine import glyphs_dir, mask_from_file

            mask_from_file(source)  # valida antes de copiar
            folder = glyphs_dir()
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / f"{safe_stem(app['Name'])}-{datetime.now():%Y%m%d%H%M%S}{source.suffix.lower()}"
            shutil.copy2(source, target)
            return f"file:{target.name}"

        def done(override):
            self.config = set_mask_override(app["Name"], override)
            self.gallery_mode.set("mask")
            self.write_log(_("Símbolo propio para {app}: {file}", app=app["Name"], file=source.name), "ok")
            pinned = bool(self.pin_state.get(app["Id"], {}).get("links"))
            self.status_var.set(_("Símbolo importado. Pulsa «Aplicar a la barra» para verlo en la barra.") if pinned else _("Símbolo importado."))
            self.request_preview()

        self.run_job(work, done, action=True, label=_("Importando símbolo…"))

    def export_pack(self) -> None:
        from tkinter import filedialog

        if self.action_busy:
            return
        style = self.current_style()
        folder = data_root() / "exports"
        folder.mkdir(parents=True, exist_ok=True)
        path = filedialog.asksaveasfilename(parent=self.root, title=_("Exportar pack"), initialdir=str(folder),
                                            initialfile=f"Transmuta-{style['id'].replace('+', '_')}.zip", defaultextension=".zip",
                                            filetypes=[(_("Pack de Transmuta"), "*.zip")])
        if not path:
            return
        pinned = [app for app in self.apps if self.pin_state.get(app["Id"], {}).get("links")] or [self.current_app()]

        def work():
            from packs import export_pack

            def progress(index, total, name):
                self.events.put(("progress", _("Exportando pack · {index}/{total} · {name}", index=index, total=total, name=name)))

            return export_pack(Path(path), pinned, style["id"], self.version, progress)

        def done(manifest):
            self.write_log(_("Pack exportado: {file} · {icons} iconos, {styles} estilos propios", file=Path(path).name,
                             icons=manifest["icons"], styles=len(manifest["styles"])), "ok")
            self.status_var.set(_("Pack exportado en {path}", path=path))

        self.run_job(work, done, action=True, label=_("Exportando pack…"))

    def import_pack(self) -> None:
        from tkinter import filedialog, messagebox

        if self.action_busy:
            return
        path = filedialog.askopenfilename(parent=self.root, title=_("Importar pack"), filetypes=[(_("Pack de Transmuta"), "*.zip")])
        if not path:
            return
        try:
            from packs import read_manifest
            manifest = read_manifest(Path(path))
        except Exception as exc:  # noqa: BLE001
            self.report_error(exc, _("Importar pack"))
            return
        details = (_("Estilo: {name}", name=manifest.get("style_name", manifest.get("style"))) + "\n"
                   + _("Estilos propios: {styles} · Símbolos: {glyphs} · Siluetas elegidas: {masks}",
                       styles=len(manifest.get("styles", [])), glyphs=len(manifest.get("glyphs", [])),
                       masks=len(manifest.get("mask_overrides", {}))) + "\n\n")
        apply_answer = messagebox.askyesnocancel(
            _("Importar pack"),
            details + _("Se instalarán sus estilos y símbolos.\n\n¿Quieres además aplicar su estilo a toda la barra?\n"
                        "(Sí = instalar y aplicar · No = solo instalar)"),
            parent=self.root,
        )
        if apply_answer is None:
            return

        def work():
            from packs import import_pack
            return import_pack(Path(path), use_theme=bool(apply_answer))

        def done(result):
            self.config = read_config()
            self.follow_var.set(bool(self.config.get("follow_theme")))
            self.reload_styles()
            self.mask_cache.clear()
            self.write_log(_("Pack importado: {styles} estilos, {glyphs} símbolos, {masks} siluetas", styles=len(result["styles"]),
                             glyphs=len(result["glyphs"]), masks=result["overrides"]), "ok")
            for skipped in result["skipped"][:3]:
                self.write_log(_("Omitido: {item}", item=skipped), "error")
            base_id, palette_id, palette_mode = split_style_id(result["manifest"].get("style", ""))
            if base_id in self.style_by_id:
                self.preview_palette = palette_id if palette_id in self.palette_by_id else ""
                if palette_mode in ("dark", "light"):
                    self.palette_mode = palette_mode
                    self.palette_mode_var.set(palette_mode)
                self.config = update_config(preview_palette=self.preview_palette, preview_palette_mode=self.palette_mode)
                self.preview_style_id = "" if base_id != "" else "mono-dark"
                self.choose_style(base_id)
                if apply_answer:
                    self.root.after(200, lambda: self.restyle_all(confirm=False))
            else:
                self.request_preview()
            self.refresh_pins()

        self.run_job(work, done, action=True, label=_("Importando pack…"))

    # ------------------------------------------------------------------ acciones
    def apply_selected(self) -> None:
        app = self.current_app()
        state = self.pin_state.get(app["Id"], {}) if app else {}
        links = list(state.get("links", []))
        if app and not links and is_packaged(app):
            self.create_store_pin()
            return
        if not app or not links:
            self.status_var.set(_("Esta aplicación no está anclada a la barra de tareas"))
            return
        style_id, override = self.preview_id(), self.current_override()
        stem = safe_stem(app["Name"]) + (f"--{safe_stem(override)}" if override else "")
        self.remember_state(_("Aplicar a {app}", app=app["Name"]))
        self.commit_override(app, override)

        def work():
            ico = data_root() / "applied" / style_id / f"{stem}.ico"
            png = data_root() / "applied" / style_id / f"{stem}.png"
            result = generate_icon(app["Name"], app.get("OriginalPath", ""), style_id, ico, png, override)
            return [apply_icon(link, Path(result["ico"])) for link in links]

        def done(backups):
            self.write_log(_("Icono aplicado a {app} · {style}", app=app["Name"], style=self.current_style()["name"]), "ok")
            self.status_var.set(_("Icono aplicado. Copia del acceso: {path}", path=backups[-1] if backups else "—"))
            self.refresh_pins()

        self.run_job(work, done, action=True, label=_("Aplicando icono a {app}…", app=app["Name"]))

    def create_store_pin(self) -> None:
        """Las apps de la Store ancladas no tienen .lnk (su icono sale del paquete). Se crea un acceso
        normal que las abre, con el icono de Transmuta, para anclarlo en su lugar."""
        from tkinter import messagebox

        app = self.current_app()
        if not app or not is_packaged(app):
            return
        style_id, override = self.preview_id(), self.current_override()
        stem = safe_stem(app["Name"]) + (f"--{safe_stem(override)}" if override else "")
        self.commit_override(app, override)
        state = self.pin_state.get(app["Id"], {})
        was_pinned = bool(state.get("store_pin") or state.get("links"))

        def work():
            ico = data_root() / "applied" / style_id / f"{stem}.ico"
            png = data_root() / "applied" / style_id / f"{stem}.png"
            result = generate_icon(app["Name"], app.get("OriginalPath", ""), style_id, ico, png, override)
            name = "".join(c for c in app["Name"] if c not in '\\/:*?"<>|').strip() or "App"
            return create_store_shortcut(data_root() / "anclar" / f"{name}.lnk", app["AppId"], Path(result["ico"]), app["Name"])

        def done(link):
            self.write_log(_("Acceso para anclar creado: {path}", path=link), "ok")
            steps = _("Se abrirá la carpeta con «{name}». Haz clic derecho sobre él y elige «Anclar a la barra de tareas» "
                      "(en Windows 11 puede estar dentro de «Mostrar más opciones»).", name=link.stem)
            if was_pinned:
                steps += "\n\n" + _("Antes, quita de la barra el anclaje que ya tienes de {app}, para no verlo dos veces.", app=app["Name"])
            steps += "\n\n" + _("Desde ese momento Transmuta la reconoce como anclada y la cambia con el resto de la barra.")
            steps += "\n\n" + _("Al abrir {app}, su ventana aparece en ese mismo botón, con el icono de Transmuta.", app=app["Name"])
            messagebox.showinfo(_("Anclar {app}", app=app["Name"]), steps, parent=self.root)
            try:
                subprocess.Popen(["explorer.exe", "/select,", str(link)], creationflags=CREATE_NO_WINDOW)
            except OSError as exc:
                self.report_error(exc, _("Abrir"))

        self.run_job(work, done, action=True, label=_("Creando acceso para {app}…", app=app["Name"]))

    def restore_selected(self) -> None:
        from tkinter import messagebox

        app = self.current_app()
        links = list(self.pin_state.get(app["Id"], {}).get("links", [])) if app else []
        if not links:
            return
        if not messagebox.askyesno(
            _("Restaurar icono original"),
            _("Se restaurará el acceso original de {app}.\n\n"
              "La app quedará excluida del watcher para que no vuelva a cambiar el icono. "
              "Puedes desmarcar la exclusión cuando quieras.\n\n¿Continuar?", app=app["Name"]),
            parent=self.root,
        ):
            return
        self.remember_state(_("Restaurar {app}", app=app["Name"]))

        def work():
            for link in links:
                restore_original(link)
                set_excluded(link, True)
            return len(links)

        def done(_count):
            self.write_log(_("Icono original restaurado: {app} (excluida del watcher)", app=app["Name"]), "ok")
            self.status_var.set(_("Icono original restaurado"))
            self.refresh_pins()

        self.run_job(work, done, action=True, label=_("Restaurando {app}…", app=app["Name"]))

    def toggle_excluded(self) -> None:
        app = self.current_app()
        links = list(self.pin_state.get(app["Id"], {}).get("links", [])) if app else []
        value = self.excluded_var.get()
        for link in links:
            self.config = set_excluded(link, value)
        if app:
            self.pin_state.setdefault(app["Id"], {})["excluded"] = value
            self.write_log(_("{app}: excluida del watcher", app=app["Name"]) if value
                           else _("{app}: incluida de nuevo en el watcher", app=app["Name"]))
        self.populate_tree()
        self.update_app_header()
        self.update_bar_style_label()

    def export_icon(self) -> None:
        from tkinter import filedialog

        app = self.current_app()
        if not app or self.action_busy:
            return
        style_id, override = self.preview_id(), self.current_override()
        stem = safe_stem(app["Name"])
        folder = data_root() / "exports" / style_id
        folder.mkdir(parents=True, exist_ok=True)
        destination = filedialog.asksaveasfilename(
            parent=self.root,
            title=_("Exportar icono"),
            initialdir=str(folder),
            initialfile=f"{stem}.ico",
            defaultextension=".ico",
            filetypes=[(_("Icono de Windows (12 tamaños)"), "*.ico"), ("PNG 256 × 256", "*.png")],
        )
        if not destination:
            return
        destination = Path(destination)

        def work():
            scratch = data_root() / "previews" / style_id
            result = generate_icon(app["Name"], app.get("OriginalPath", ""), style_id, scratch / f"{stem}.ico", scratch / f"{stem}.png", override)
            source = Path(result["png"] if destination.suffix.lower() == ".png" else result["ico"])
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            return destination

        def done(path):
            self.write_log(_("Exportado: {file}", file=path.name), "ok")
            self.status_var.set(_("Exportado en {path}", path=path))

        self.run_job(work, done, action=True, label=_("Exportando…"))

    def restyle_all(self, confirm: bool = True) -> None:
        from tkinter import messagebox

        style = self.current_style()
        pinned = sum(1 for state in self.pin_state.values() if state.get("links") and not state.get("excluded"))
        if confirm and self.config.get("confirm_restyle", True) and not messagebox.askyesno(
            _("Aplicar a toda la barra"),
            (_("Con el tema {mode} de Windows, el watcher usará «{name}» y se aplicará a los anclajes no excluidos "
               "({count} reconocidos en el inventario, más los que no lo estén).",
               mode=_("claro") if windows_theme() == "light" else _("oscuro"), name=style["name"], count=pinned)
             if self.config.get("follow_theme") else
             _("El watcher usará «{name}» a partir de ahora y se aplicará a los anclajes no excluidos "
               "({count} reconocidos en el inventario, más los que no lo estén).", name=style["name"], count=pinned))
            + (("\n\n" + _("La silueta «{mask}» también se usará en todos.", mask=mask_label(self.sticky_mask) if self.sticky_mask else _("Auto")))
               if self.sticky_mask is not None else "")
            + "\n\n" + _("Si no te gusta, «Revertir» deja la barra como estaba. ¿Continuar?"),
            parent=self.root,
        ):
            return
        self.remember_state(_("Aplicar a todos"))
        if self.sticky_mask is not None:
            self.config = set_mask_for_all(self.sticky_mask)
        if self.config.get("follow_theme"):
            mode = windows_theme()
            themes = dict(self.config.get("theme_styles", {}))
            themes[mode] = self.preview_style_id
            self.config = update_config(theme_styles=themes, style=self.preview_style_id, palette=self.preview_palette,
                                        palette_mode=self.palette_mode)
        else:
            self.config = update_config(style=self.preview_style_id, palette=self.preview_palette, palette_mode=self.palette_mode)
        self.update_bar_style_label()
        self.render_gallery()

        def work():
            import watcher

            def progress(index, total, name):
                self.events.put(("progress", _("Aplicando {style} · {index}/{total} · {name}", style=style["name"], index=index, total=total, name=name)))

            return watcher.restyle_all(effective_style(read_config()), progress, force=True)

        def done(result):
            errors = result["errors"]
            self.write_log(_("{style} aplicado a {applied}/{total} anclajes", style=style["name"], applied=len(result["applied"]),
                             total=result["total"]), "error" if errors else "ok")
            for error in errors[:5]:
                self.write_log(error, "error")
            if result.get("skipped"):
                self.write_log(_("Sin cambios (no se reconoce su icono original): {names}", names=", ".join(result["skipped"])))
            self.status_var.set(_("Barra actualizada") + (_(" con {count} errores", count=len(errors)) if errors else ""))
            self.refresh_pins()

        self.run_job(work, done, action=True, label=_("Aplicando {style} a la barra…", style=style["name"]))

    def remember_state(self, reason: str) -> None:
        """Guarda cómo está la barra antes de un cambio, para «Revertir»."""
        try:
            take_snapshot(reason)
        except Exception as exc:  # noqa: BLE001 - sin copia no se bloquea el cambio, pero se avisa
            self.write_log(_("No se pudo guardar el estado para revertir: {error}", error=exc), "error")
        self.update_actions()
        self.update_bar_style_label()

    def revert_last(self) -> None:
        from tkinter import messagebox

        snapshots = list_snapshots()
        if self.action_busy or not snapshots:
            return
        info = snapshot_info(snapshots[0])
        if not messagebox.askyesno(
            _("Revertir al estado anterior"),
            _("La barra volverá a como estaba antes de «{what}» ({time}): iconos, estilo y siluetas.\n\n¿Continuar?",
              what=info.get("reason") or "—", time=str(info.get("time", "")).replace("T", " ")[:16]),
            parent=self.root,
        ):
            return

        def work():
            import watcher

            with watcher.restyle_lock():
                return restore_snapshot(snapshots[0])

        def done(result):
            self.config = read_config()
            self.write_log(_("Barra revertida a antes de «{what}»: {count} iconos", what=result["reason"], count=len(result["restored"])), "ok")
            if result["missing"]:
                self.write_log(_("Ya no están anclados (no se vuelven a anclar): {names}", names=", ".join(result["missing"])))
            self.status_var.set(_("Barra revertida"))
            try:
                refresh_icon_cache()
            except Exception:  # noqa: BLE001
                pass
            self.sync_theme_controls()
            self.follow_var.set(bool(self.config.get("follow_theme")))
            self.update_bar_style_label()
            self.render_gallery()
            self.refresh_pins()

        self.run_job(work, done, action=True, label=_("Revirtiendo la barra…"))

    def scan_apps(self) -> None:
        output = data_root() / "scan"

        def work():
            return scan_inventory(output)

        def done(apps):
            self.set_apps(apps)
            self.mask_cache.clear()
            if self.current_id not in self.app_by_id and apps:
                self.current_id = apps[0]["Id"]
            self.write_log(_("Inventario actualizado: {count} aplicaciones", count=len(apps)), "ok")
            self.status_var.set(_("Inventario actualizado: {count} aplicaciones", count=len(apps)))
            self.populate_tree()
            self.load_thumbnails()
            self.refresh_pins()
            self.request_preview()

        self.run_job(work, done, action=True, label=_("Escaneando aplicaciones instaladas…"))

    def refresh_windows_icons(self) -> None:
        self.run_job(refresh_icon_cache, lambda _r: self.write_log(_("Caché de iconos de Explorer refrescada"), "ok"),
                     action=True, label=_("Refrescando iconos de Windows…"))

    # ------------------------------------------------------------------ watcher
    def watcher_status_path(self) -> Path:
        current = data_root() / "watcher" / "status.json"
        return current if current.is_file() else legacy_root() / "watcher" / "status.json"

    def refresh_watcher(self) -> None:
        color, title, detail = P["faint"], _("Watcher no detectado"), _("No hay estado del watcher todavía.")
        alive = False
        try:
            status = json.loads(self.watcher_status_path().read_text(encoding="utf-8"))
            age = time.time() - datetime.fromisoformat(status["last_scan"].replace("Z", "+00:00")).timestamp()
            running = process_alive(int(status.get("pid", 0)))
            alive = (running and age < 600) if running is not None else age < 10
            counts = _("{custom}/{pinned} anclajes transmutados", custom=status["custom_links"], pinned=status["pinned_links"])
            if status.get("excluded_links"):
                counts += " · " + _("{count} excluidos", count=status["excluded_links"])
            failures = int(status.get("failures", 0))
            if alive and status.get("paused"):
                color, title = P["warning"], _("Watcher en pausa")
            elif alive and age > 15:
                color, title = P["warning"], _("Watcher trabajando…")
            elif alive:
                color, title = (P["error"], _("Watcher activo · {count} fallos", count=failures)) if failures else (P["success"], _("Watcher activo"))
            else:
                color, title = P["faint"], _("Watcher detenido")
            detail = counts + ("\n" + _("{count} con error (ver registro)", count=failures) if failures else "")
            if alive and status.get("memory_mb"):
                detail += "\n" + _("Memoria del watcher: {mb} MB (funciona aunque cierres esta ventana)", mb=round(float(status["memory_mb"])))
            custom = status.get("custom_links")
            if self.last_custom_count is not None and custom != self.last_custom_count:
                self.refresh_pins()
            self.last_custom_count = custom
        except Exception:
            pass
        self.watcher_alive = alive
        self.watcher_dot.itemconfigure(self.watcher_dot_item, fill=color)
        self.watcher_var.set(title)
        self.watcher_detail_var.set(detail)
        if not self.action_busy:
            self.watcher_button.configure(text=_("Detener") if alive else _("Iniciar"))
        self.root.after(2000, self.refresh_watcher)

    def toggle_watcher(self) -> None:
        if self.watcher_alive:
            self.run_job(self._stop_watcher, lambda _r: self.write_log(_("Watcher detenido")), action=True, label=_("Deteniendo watcher…"))
        else:
            def work():
                self._stop_watcher()
                subprocess.Popen(cli_command("--watch"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=CREATE_NO_WINDOW, close_fds=True)
            self.run_job(work, lambda _r: self.write_log(_("Watcher iniciado sin consola"), "ok"), action=True, label=_("Iniciando watcher…"))

    def restart_watcher(self) -> None:
        def work():
            self._stop_watcher()
            subprocess.Popen(cli_command("--watch"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=CREATE_NO_WINDOW, close_fds=True)
        self.run_job(work, lambda _r: self.write_log(_("Watcher reiniciado"), "ok"), action=True, label=_("Reiniciando watcher…"))

    def _stop_watcher(self):
        """Parada limpia (quita el icono de la bandeja); si no responde, se cierra el proceso."""
        return stop_watcher()

    def toggle_autostart(self) -> None:
        enabled = self.autostart_var.get()
        self.config = update_config(autostart=enabled)

        def work():
            if enabled:
                install_startup()
            else:
                disable_startup()

        def failed(exc):
            self.autostart_var.set(not enabled)
            self.config = update_config(autostart=not enabled)
            self.report_error(exc, _("Inicio con Windows"))

        self.run_job(work, lambda _r: self.write_log(_("Inicio con Windows activado") if enabled else _("Inicio con Windows desactivado"), "ok"),
                     on_error=failed, action=True, label=_("Configurando inicio con Windows…"))

    # ------------------------------------------------------------------ hilos
    def run_job(self, function, on_success, on_error=None, action: bool = False, label: str = "") -> bool:
        if on_error is None and label:
            context = label.rstrip("…. ")
            on_error = lambda exc: self.report_error(exc, context)  # noqa: E731
        if action:
            if self.action_busy:
                self.status_var.set(_("Ya hay una tarea en curso"))
                return False
            self.action_busy = True
            self.progress.grid()
            self.progress.start(12)
            self.status_var.set(label or _("Trabajando…"))
            self.update_actions()
            self.watcher_button.state(["disabled"])

        def target():
            try:
                self.events.put(("done", True, function(), on_success, on_error, action))
            except Exception as exc:  # noqa: BLE001 - se informa en la GUI
                self.events.put(("done", False, exc, on_success, on_error, action))

        threading.Thread(target=target, daemon=True).start()
        return True

    def pump(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "progress":
                    self.status_var.set(event[1])
                    continue
                _kind, ok, payload, on_success, on_error, action = event
                if action:
                    self.action_busy = False
                    self.progress.stop()
                    self.progress.grid_remove()
                    self.update_actions()
                try:
                    if ok:
                        on_success(payload)
                    else:
                        (on_error or self.report_error)(payload)
                except Exception as exc:  # noqa: BLE001 - un fallo de UI no debe parar la cola
                    self.report_error(exc)
        except queue.Empty:
            pass
        self.root.after(60, self.pump)

    def report_error(self, exc, context: str = "") -> None:
        message = str(exc).strip() or exc.__class__.__name__
        first = message.splitlines()[0][:240]
        self.status_var.set(f"{context + ': ' if context else ''}{first}")
        self.write_log(f"{context + ': ' if context else ''}{message[:600]}", "error")

    # ------------------------------------------------------------------ registro
    def write_log(self, message: str, kind: str = "") -> None:
        stamp = datetime.now().strftime("%H:%M")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{stamp}  ", ("time",))
        self.log_text.insert("end", message + "\n", (kind,) if kind else ())
        lines = int(self.log_text.index("end-1c").split(".")[0])
        if lines > 300:
            self.log_text.delete("1.0", f"{lines - 300}.0")
        self.log_text.configure(state="disabled")
        self.log_text.see("end")
        try:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            with self.log_file.open("a", encoding="utf-8") as handle:
                handle.write(f"{datetime.now(timezone.utc).isoformat()}\t{kind or 'info'}\t{message}\n")
        except OSError:
            pass

    def open_logs(self) -> None:
        self.open_path(self.log_file if self.log_file.is_file() else data_root() / "logs")

    def open_path(self, path: Path) -> None:
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except (AttributeError, OSError) as exc:
            self.report_error(exc, _("Abrir"))

    # ------------------------------------------------------------------ cierre y sonda
    def write_probe(self) -> None:
        report = {
            "title": self.root.title(),
            "styles": len(self.styles),
            "apps": len(self.apps),
            "pinned": sum(1 for state in self.pin_state.values() if state.get("links")),
            "watcher": self.watcher_var.get(),
            "preview_ready": bool(self.last_preview),
            "scale": self.s,
            "data_root": str(data_root()),
        }
        (data_root() / "gui-probe.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        self.root.destroy()

    def on_close(self) -> None:
        if self.action_busy:
            from tkinter import messagebox
            if not messagebox.askyesno(_("Cerrar"), _("Hay una tarea en curso. ¿Quieres cerrar igualmente?"), parent=self.root):
                return
        self.root.destroy()
