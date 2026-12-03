"""Ventana de opciones (engranaje de la cabecera, Ctrl+,).

Usa las mismas variables y acciones que la ventana principal, así que cambiar algo aquí es
exactamente lo mismo que cambiarlo antes desde el panel lateral.
"""
from __future__ import annotations

from i18n import NATIVE_NAMES, _
import tema
from tema import PALETTE as P


class OptionsDialog:
    def __init__(self, gui):
        import tkinter as tk
        from tkinter import ttk

        self.gui, self.tk, self.ttk = gui, tk, ttk
        px = gui.px
        self.win = win = tk.Toplevel(gui.root)
        win.title(_("Opciones"))
        win.configure(bg=P["bg"])
        win.transient(gui.root)
        win.resizable(False, False)
        win.bind("<Escape>", lambda _e: win.destroy())

        body = ttk.Frame(win, style="Panel.TFrame", padding=px(20))
        body.grid(row=0, column=0, sticky="nsew", padx=px(12), pady=px(12))
        body.columnconfigure(1, weight=1)
        wrap = px(380)
        self.row = 0

        def section(text: str, first: bool = False) -> None:
            ttk.Label(body, text=text.upper(), style="Section.TLabel").grid(
                row=self.row, column=0, columnspan=2, sticky="w", pady=(0 if first else px(16), px(6)))
            self.row += 1

        def check(text: str, variable, command, hint: str = "", state: str = "normal"):
            box = ttk.Checkbutton(body, text=text, variable=variable, command=command)
            box.grid(row=self.row, column=0, columnspan=2, sticky="w", pady=(px(2), 0))
            if state == "disabled":
                box.state(["disabled"])
            self.row += 1
            if hint:
                ttk.Label(body, text=hint, style="PanelFaint.TLabel", wraplength=wrap, justify="left").grid(
                    row=self.row, column=0, columnspan=2, sticky="w", padx=(px(26), 0), pady=(0, px(4)))
                self.row += 1
            return box

        # General ----------------------------------------------------------
        section(_("General"), first=True)
        title = _("Idioma")  # con «Language» al lado para encontrarlo aunque no se entienda el idioma actual
        ttk.Label(body, text=title if title == "Language" else f"{title} · Language", style="Panel.TLabel").grid(row=self.row, column=0, sticky="w", pady=px(2))
        self.language_codes = ["auto", *NATIVE_NAMES]
        labels = [_("Automático (idioma de Windows)"), *NATIVE_NAMES.values()]
        self.language_combo = ttk.Combobox(body, state="readonly", values=labels, width=28, font=tema.FONTS["small"])
        current = gui.language_var.get()
        self.language_combo.set(labels[self.language_codes.index(current)] if current in self.language_codes else labels[0])
        self.language_combo.grid(row=self.row, column=1, sticky="e", padx=(px(16), 0), pady=px(2))
        self.language_combo.bind("<<ComboboxSelected>>", lambda _e: self.language_selected())
        self.row += 1
        check(_("Pedir confirmación antes de aplicar a toda la barra"), gui.confirm_var, gui.toggle_confirm_restyle)

        # Watcher ----------------------------------------------------------
        section(_("Watcher"))
        check(_("Iniciar con Windows"), gui.autostart_var, gui.toggle_autostart,
              _("El watcher arranca al iniciar sesión y aplica tu pack a las apps que anclas."))
        check(_("Icono en la bandeja"), gui.tray_var, gui.toggle_tray,
              _("Muestra el watcher junto al reloj: abrir Transmuta, pausar, avisos y cerrar. Reinicia el watcher para aplicarlo."))
        check(_("Avisos al aplicar iconos"), gui.notify_var, gui.toggle_notifications)

        # Datos --------------------------------------------------------------
        section(_("Datos"))
        tools = ttk.Frame(body, style="Panel.TFrame")
        tools.grid(row=self.row, column=0, columnspan=2, sticky="w")
        self.row += 1
        ttk.Button(tools, text=_("Abrir carpeta de datos"), style="Ghost.TButton",
                   command=lambda: gui.open_path(gui.data_folder())).grid(row=0, column=0, padx=(0, px(6)))
        ttk.Button(tools, text=_("Abrir registro"), style="Ghost.TButton", command=gui.open_logs).grid(row=0, column=1, padx=(0, px(6)))
        ttk.Button(tools, text=_("Refrescar iconos"), style="Ghost.TButton", command=gui.refresh_windows_icons).grid(row=0, column=2)
        ttk.Label(body, text=str(gui.data_folder()), style="PanelFaint.TLabel", wraplength=wrap, justify="left").grid(
            row=self.row, column=0, columnspan=2, sticky="w", pady=(px(6), 0))
        self.row += 1

        # Actualizaciones ----------------------------------------------------
        section(_("Actualizaciones"))
        updates = ttk.Frame(body, style="Panel.TFrame")
        updates.grid(row=self.row, column=0, columnspan=2, sticky="ew")
        updates.columnconfigure(0, weight=1)
        self.row += 1
        ttk.Label(updates, text=_("Versión {version}", version=gui.version), style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(updates, text=_("Buscar actualizaciones"), style="Ghost.TButton", command=gui.check_updates).grid(row=0, column=1, sticky="e")
        self.auto_updates = tk.BooleanVar(value=False)
        check(_("Buscar actualizaciones al iniciar (próximamente)"), self.auto_updates, lambda: None, state="disabled")

        # Acerca de ----------------------------------------------------------
        section(_("Acerca de"))
        ttk.Label(body, text=_("Transmuta está hecha con vibecoding: programada conversando con Claude (Anthropic), "
                               "revisando y probando cada cambio."),
                  style="PanelMuted.TLabel", wraplength=wrap, justify="left").grid(row=self.row, column=0, columnspan=2, sticky="w")
        self.row += 1

        buttons = ttk.Frame(body, style="Panel.TFrame")
        buttons.grid(row=self.row, column=0, columnspan=2, sticky="e", pady=(px(18), 0))
        ttk.Button(buttons, text=_("Cerrar"), style="Accent.TButton", command=win.destroy).grid(row=0, column=0)

        self.center_on(gui.root)
        tema.dark_title_bar(win)
        win.grab_set()

    def language_selected(self) -> None:
        index = self.language_combo.current()
        if index < 0:
            return
        self.gui.language_var.set(self.language_codes[index])
        self.gui.language_changed(parent=self.win)

    def center_on(self, parent) -> None:
        self.win.update_idletasks()
        width, height = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - height) // 4)
        self.win.geometry(f"+{max(0, x)}+{max(0, y)}")
