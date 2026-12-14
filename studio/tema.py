from __future__ import annotations

import ctypes
import tkinter as tk
from tkinter import ttk

# Paleta neutra tipo Windows 11 oscuro con un único acento.
PALETTE = {
    "bg": "#111214",
    "panel": "#191A1D",
    "elevated": "#222327",
    "hover": "#2B2D32",
    "selected": "#2E3350",
    "text": "#F2F2F3",
    "muted": "#9A9CA3",
    "faint": "#6B6E76",
    "accent": "#7C8CFF",
    "accent_hover": "#96A3FF",
    "on_accent": "#0E0F14",
    "border": "#2E3036",
    "success": "#63C78A",
    "warning": "#E3B85C",
    "error": "#E27676",
    "danger_text": "#C98A8A",
    "danger_text_hover": "#E3A9A9",
    "danger_border": "#5A3A3D",
    "danger_hover": "#2E2224",
    "taskbar_dark": "#1C1C1C",
    "taskbar_light": "#EEEEEE",
}
FONTS = {
    "base": ("Segoe UI", 10),
    "small": ("Segoe UI", 9),
    "tiny": ("Segoe UI", 8),
    "title": ("Segoe UI Semibold", 16),
    "subtitle": ("Segoe UI", 10),
    "heading": ("Segoe UI Semibold", 11),
    "section": ("Segoe UI Semibold", 8),
    "app": ("Segoe UI Semibold", 15),
    "mono": ("Cascadia Mono", 9),
    "accent": ("Segoe UI Semibold", 10),
    "hero": ("Segoe UI Semibold", 11),
}


def use_language(language: str) -> None:
    """Segoe UI no tiene ideogramas: en chino se usa Microsoft YaHei UI (incluida en Windows 10/11),
    que también dibuja bien el texto latino. Las seminegritas pasan a negrita."""
    if language != "zh":
        return
    for key, font in list(FONTS.items()):
        if font[0] == "Segoe UI":
            FONTS[key] = ("Microsoft YaHei UI", font[1])
        elif font[0] == "Segoe UI Semibold":
            FONTS[key] = ("Microsoft YaHei UI", font[1], "bold")


def enable_dpi_awareness() -> None:
    """Sin esto Windows escala la ventana como un bitmap y los iconos 'a tamaño real' salen borrosos.
    Debe llamarse antes de crear Tk()."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def scale_factor(root: tk.Misc) -> float:
    """1.0 a 100 %, 1.25 a 125 %, 1.5 a 150 %…"""
    try:
        return max(1.0, round(float(root.winfo_fpixels("1i")) / 96.0, 2))
    except Exception:
        return 1.0


def apply(root: tk.Misc, scale: float = 1.0) -> None:
    """Aplica el tema una sola vez por intérprete Tcl y no por cada Toplevel."""
    if getattr(root, "_transmuta_theme", False):
        return
    root._transmuta_theme = True
    p = PALETTE

    def px(value: float) -> int:
        return max(1, round(value * scale))

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=p["bg"], foreground=p["text"], font=FONTS["base"], bordercolor=p["border"],
                    lightcolor=p["border"], darkcolor=p["border"], troughcolor=p["elevated"], focuscolor=p["accent"])

    # Superficies
    style.configure("TFrame", background=p["bg"])
    style.configure("Panel.TFrame", background=p["panel"])
    style.configure("Elevated.TFrame", background=p["elevated"])
    style.configure("Rule.TFrame", background=p["border"])

    # Texto
    style.configure("TLabel", background=p["bg"], foreground=p["text"], font=FONTS["base"])
    style.configure("Muted.TLabel", background=p["bg"], foreground=p["muted"], font=FONTS["small"])
    style.configure("Title.TLabel", background=p["bg"], foreground=p["text"], font=FONTS["title"])
    style.configure("Panel.TLabel", background=p["panel"], foreground=p["text"], font=FONTS["base"])
    style.configure("PanelMuted.TLabel", background=p["panel"], foreground=p["muted"], font=FONTS["small"])
    style.configure("PanelFaint.TLabel", background=p["panel"], foreground=p["faint"], font=FONTS["tiny"])
    style.configure("Heading.TLabel", background=p["panel"], foreground=p["text"], font=FONTS["heading"])
    style.configure("Section.TLabel", background=p["panel"], foreground=p["faint"], font=FONTS["section"])
    style.configure("App.TLabel", background=p["panel"], foreground=p["text"], font=FONTS["app"])
    style.configure("Status.TLabel", background=p["bg"], foreground=p["muted"], font=FONTS["small"])
    for name, color in (("Success", p["success"]), ("Warning", p["warning"]), ("Error", p["error"]), ("Accent", p["accent"])):
        style.configure(f"{name}.TLabel", background=p["panel"], foreground=color, font=FONTS["small"])

    # Botones
    style.configure("TButton", background=p["elevated"], foreground=p["text"], bordercolor=p["border"],
                    lightcolor=p["elevated"], darkcolor=p["elevated"], padding=(px(12), px(7)), font=FONTS["base"],
                    focusthickness=0)
    style.map("TButton",
              background=[("disabled", p["panel"]), ("pressed", p["selected"]), ("active", p["hover"])],
              foreground=[("disabled", p["faint"])],
              bordercolor=[("focus", p["accent"])],
              lightcolor=[("active", p["hover"])], darkcolor=[("active", p["hover"])])
    style.configure("Accent.TButton", background=p["accent"], foreground=p["on_accent"], bordercolor=p["accent"],
                    lightcolor=p["accent"], darkcolor=p["accent"], font=FONTS["accent"])
    style.map("Accent.TButton",
              background=[("disabled", p["elevated"]), ("pressed", p["accent_hover"]), ("active", p["accent_hover"])],
              foreground=[("disabled", p["faint"])],
              bordercolor=[("disabled", p["elevated"])],
              lightcolor=[("active", p["accent_hover"]), ("disabled", p["elevated"])],
              darkcolor=[("active", p["accent_hover"]), ("disabled", p["elevated"])])
    # Acción principal de toda la barra: más alta y con letra mayor que el resto
    style.configure("Hero.TButton", background=p["accent"], foreground=p["on_accent"], bordercolor=p["accent"],
                    lightcolor=p["accent"], darkcolor=p["accent"], font=FONTS["hero"], padding=(px(14), px(11)))
    style.map("Hero.TButton",
              background=[("disabled", p["elevated"]), ("pressed", p["accent_hover"]), ("active", p["accent_hover"])],
              foreground=[("disabled", p["faint"])],
              bordercolor=[("disabled", p["elevated"]), ("focus", p["on_accent"])],
              lightcolor=[("active", p["accent_hover"]), ("disabled", p["elevated"])],
              darkcolor=[("active", p["accent_hover"]), ("disabled", p["elevated"])])
    style.configure("Ghost.TButton", background=p["panel"], foreground=p["muted"], bordercolor=p["panel"],
                    lightcolor=p["panel"], darkcolor=p["panel"], padding=(px(8), px(5)), font=FONTS["small"])
    style.map("Ghost.TButton", background=[("active", p["hover"])], foreground=[("active", p["text"]), ("disabled", p["faint"])],
              lightcolor=[("active", p["hover"])], darkcolor=[("active", p["hover"])])
    style.configure("Link.TButton", background=p["bg"], foreground=p["muted"], bordercolor=p["bg"],
                    lightcolor=p["bg"], darkcolor=p["bg"], padding=(px(6), px(2)), font=FONTS["small"])
    style.map("Link.TButton", background=[("active", p["bg"])], foreground=[("active", p["accent"])],
              lightcolor=[("active", p["bg"])], darkcolor=[("active", p["bg"])])

    # Acción destructiva: rojo apagado, que se lee como «borrar» sin gritar.
    style.configure("Danger.TButton", background=p["panel"], foreground=p["danger_text"], bordercolor=p["danger_border"],
                    lightcolor=p["panel"], darkcolor=p["panel"], padding=(px(10), px(5)), font=FONTS["small"])
    style.map("Danger.TButton",
              background=[("pressed", p["danger_hover"]), ("active", p["danger_hover"])],
              foreground=[("active", p["danger_text_hover"]), ("disabled", p["faint"])],
              bordercolor=[("active", p["danger_text"])],
              lightcolor=[("active", p["danger_hover"])], darkcolor=[("active", p["danger_hover"])])

    # Control segmentado (Radiobutton con aspecto de botón)
    style.configure("Seg.Toolbutton", background=p["elevated"], foreground=p["muted"], bordercolor=p["elevated"],
                    lightcolor=p["elevated"], darkcolor=p["elevated"], padding=(px(10), px(5)), font=FONTS["small"],
                    anchor="center")
    style.map("Seg.Toolbutton",
              background=[("selected", p["selected"]), ("active", p["hover"])],
              foreground=[("selected", p["text"]), ("active", p["text"])],
              bordercolor=[("selected", p["selected"])],
              lightcolor=[("selected", p["selected"])], darkcolor=[("selected", p["selected"])])

    # Casillas
    style.configure("TCheckbutton", background=p["panel"], foreground=p["text"], font=FONTS["base"],
                    indicatorbackground=p["elevated"], indicatorforeground=p["text"])
    style.map("TCheckbutton", background=[("active", p["panel"])],
              indicatorbackground=[("selected", p["accent"]), ("active", p["hover"])],
              indicatorforeground=[("selected", p["on_accent"])],
              foreground=[("disabled", p["faint"])])

    # Campos
    style.configure("TEntry", fieldbackground=p["elevated"], foreground=p["text"], insertcolor=p["text"],
                    bordercolor=p["border"], lightcolor=p["elevated"], darkcolor=p["elevated"], padding=(px(10), px(7)))
    style.map("TEntry", bordercolor=[("focus", p["accent"])], lightcolor=[("focus", p["accent"])])
    style.configure("TCombobox", fieldbackground=p["elevated"], background=p["elevated"], foreground=p["text"],
                    arrowcolor=p["text"], bordercolor=p["border"], padding=px(6))
    style.map("TCombobox", fieldbackground=[("readonly", p["elevated"])], foreground=[("readonly", p["text"])])
    root.option_add("*TCombobox*Listbox.background", p["elevated"])
    root.option_add("*TCombobox*Listbox.foreground", p["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["selected"])

    # Lista de aplicaciones
    style.configure("Apps.Treeview", background=p["panel"], fieldbackground=p["panel"], foreground=p["text"],
                    bordercolor=p["panel"], lightcolor=p["panel"], darkcolor=p["panel"], rowheight=px(32),
                    font=FONTS["base"], borderwidth=0)
    style.map("Apps.Treeview", background=[("selected", p["selected"])], foreground=[("selected", p["text"])])
    style.layout("Apps.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    # Barras
    for orient in ("Vertical", "Horizontal"):
        style.configure(f"{orient}.TScrollbar", background=p["elevated"], troughcolor=p["panel"], bordercolor=p["panel"],
                        lightcolor=p["elevated"], darkcolor=p["elevated"], arrowcolor=p["muted"], gripcount=0,
                        arrowsize=px(11))
        style.map(f"{orient}.TScrollbar", background=[("active", p["hover"])])
    style.configure("Horizontal.TProgressbar", background=p["accent"], troughcolor=p["elevated"], bordercolor=p["bg"],
                    lightcolor=p["accent"], darkcolor=p["accent"], thickness=px(4))


def _colorref(hex_color: str) -> int:
    value = hex_color.lstrip("#")
    r, g, b = int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    return (b << 16) | (g << 8) | r


def dark_title_bar(root: tk.Tk) -> None:
    """Barra de título oscura. DWM necesita el HWND del marco (GetParent), no el del contenido:
    con winfo_id() a secas la llamada no tiene efecto y la barra queda blanca."""
    try:
        root.update_idletasks()
        user32, dwmapi = ctypes.windll.user32, ctypes.windll.dwmapi
        hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
        enabled = ctypes.c_int(1)
        for attribute in (20, 19):  # 19 en Windows 10 anteriores a 20H1
            if dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attribute, ctypes.byref(enabled), ctypes.sizeof(enabled)) == 0:
                break
        # Windows 11: borde y fondo del título con la paleta (Windows 10 lo ignora).
        for attribute, color in ((34, PALETTE["border"]), (35, PALETTE["bg"])):
            value = ctypes.c_int(_colorref(color))
            dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attribute, ctypes.byref(value), ctypes.sizeof(value))
        # Fuerza a redibujar el marco ya visible (SWP_NOMOVE|NOSIZE|NOZORDER|NOACTIVATE|FRAMECHANGED).
        user32.SetWindowPos(ctypes.c_void_p(hwnd), None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
    except Exception:
        pass
