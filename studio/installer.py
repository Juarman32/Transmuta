"""Instalador autocontenido de Transmuta.

El exe del instalador lleva dentro payload.zip (la build completa de Transmuta) y
payload_info.json (versión). Instala por usuario, sin administrador.

Uso silencioso (para pruebas o despliegue):
    Transmuta-Setup.exe --silent [--dir RUTA] [--desktop] [--no-startup] [--no-launch] [--no-shortcuts]
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import zipfile

import i18n
from i18n import _
import setup_support as setup

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def resource(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


def payload_version() -> str:
    try:
        return json.loads(resource("payload_info.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "?"


def install(target: Path, desktop: bool, startup: bool, shortcuts: bool, progress=lambda *_: None) -> Path:
    """Instala o actualiza. Devuelve la ruta del exe instalado."""
    version = payload_version()
    target = target.expanduser().resolve()
    exe = target / setup.EXE_NAME
    progress(0.05, _("Preparando la carpeta…"))
    target.mkdir(parents=True, exist_ok=True)
    if exe.is_file():
        progress(0.1, _("Cerrando la versión anterior…"))
        setup.request_watcher_stop(target)
        setup.stop_processes_in(target)
        shutil.rmtree(target / "_internal", ignore_errors=True)
    with zipfile.ZipFile(resource("payload.zip")) as archive:
        members = [item for item in archive.infolist() if not item.is_dir()]
        for index, member in enumerate(members, 1):
            relative = Path(*Path(member.filename.replace("\\", "/")).parts[1:])  # quita "Transmuta/"
            if not relative.parts or ".." in relative.parts:
                continue
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, open(destination, "wb") as handle:
                shutil.copyfileobj(source, handle)
            if index % 40 == 0 or index == len(members):
                progress(0.1 + 0.7 * index / len(members), _("Copiando archivos… {index}/{total}", index=index, total=len(members)))
    if not exe.is_file():
        raise RuntimeError(_("La instalación no contiene Transmuta.exe"))
    progress(0.82, _("Registrando la aplicación…"))
    setup.register_uninstall(target, version)
    if shortcuts:
        progress(0.86, _("Creando accesos directos…"))
        setup.create_shortcut(setup.start_menu_link(), exe, description=_("Transmuta los iconos de tu barra de tareas"))
        if desktop:
            setup.create_shortcut(setup.desktop_link(), exe, description=_("Transmuta los iconos de tu barra de tareas"))
    data = setup.user_data_dir()
    data.mkdir(parents=True, exist_ok=True)
    config = data / "config.json"
    current = {}
    if config.is_file():
        try:
            current = json.loads(config.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            current = {}
    current["autostart"] = bool(startup)
    current.setdefault("language", "auto")
    config.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    if startup:
        progress(0.92, _("Configurando el inicio con Windows…"))
        setup.create_shortcut(setup.startup_link(), exe, "--watch", _("Transmuta: aplica el pack elegido a los nuevos anclajes"),
                              minimized=True)
        subprocess.Popen([str(exe), "--watch"], cwd=str(target), close_fds=True, creationflags=CREATE_NO_WINDOW)
    elif setup.belongs_to(setup.link_target(setup.startup_link()), target):
        setup.startup_link().unlink()  # solo si era de esta instalación
    progress(1.0, _("Instalación completada"))
    return exe


class InstallerGUI:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk
        import tema

        self.tk, self.ttk, self.root = tk, ttk, root
        self.s = tema.scale_factor(root)
        tema.apply(root, self.s)
        px = self.px
        P = tema.PALETTE
        self.events: queue.Queue = queue.Queue()
        self.exe: Path | None = None
        version = payload_version()
        root.title(_("Instalar Transmuta {version}", version=version))
        root.configure(bg=P["bg"])
        root.resizable(False, False)
        try:
            root.iconbitmap(default=str(resource("assets") / "studio.ico"))
        except Exception:
            pass

        body = ttk.Frame(root, padding=(px(28), px(24)))
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)
        logo_path = resource("assets") / "studio.png"
        if logo_path.is_file():
            self.logo = tk.PhotoImage(file=str(logo_path))
            factor = max(1, round(256 / px(72)))
            self.logo = self.logo.subsample(factor, factor)
            tk.Label(body, image=self.logo, bg=P["bg"]).grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, px(16)))
        ttk.Label(body, text="Transmuta", style="Title.TLabel").grid(row=0, column=1, sticky="w")
        ttk.Label(body, text=_("Versión {version} · transmuta los iconos de tu barra de tareas", version=version), style="Muted.TLabel").grid(row=1, column=1, sticky="nw")

        panel = ttk.Frame(body, style="Panel.TFrame", padding=px(18))
        panel.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(px(20), 0))
        panel.columnconfigure(0, weight=1)
        ttk.Label(panel, text=_("Carpeta de instalación").upper(), style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        self.dir_var = tk.StringVar(value=str(setup.installed_location() or setup.default_install_dir()))
        ttk.Entry(panel, textvariable=self.dir_var, width=46).grid(row=1, column=0, sticky="ew", pady=(px(6), px(14)))
        ttk.Button(panel, text=_("Cambiar…"), style="Ghost.TButton", command=self.choose_dir).grid(row=1, column=1, padx=(px(8), 0), pady=(px(6), px(14)))
        self.desktop_var = tk.BooleanVar(value=False)
        self.startup_var = tk.BooleanVar(value=True)
        self.launch_var = tk.BooleanVar(value=True)
        for row, (text, var) in enumerate(((_("Acceso directo en el escritorio"), self.desktop_var),
                                           (_("Iniciar el watcher con Windows (aplica tu pack a los nuevos anclajes)"), self.startup_var),
                                           (_("Abrir Transmuta al terminar"), self.launch_var)), start=2):
            ttk.Checkbutton(panel, text=text, variable=var).grid(row=row, column=0, columnspan=2, sticky="w", pady=px(3))
        ttk.Label(panel, text=_("Se instala solo para tu usuario y no necesita permisos de administrador. "
                                "Tus ajustes se guardan en %LOCALAPPDATA%\\Transmuta."),
                  style="PanelFaint.TLabel", wraplength=px(460), justify="left").grid(row=5, column=0, columnspan=2, sticky="w", pady=(px(10), 0))

        self.status_var = tk.StringVar(value=_("Listo para instalar"))
        ttk.Label(body, textvariable=self.status_var, style="Status.TLabel").grid(row=3, column=0, columnspan=2, sticky="w", pady=(px(16), px(6)))
        self.progress = ttk.Progressbar(body, mode="determinate", maximum=1.0)
        self.progress.grid(row=4, column=0, columnspan=2, sticky="ew")
        buttons = ttk.Frame(body)
        buttons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(px(18), 0))
        self.cancel_button = ttk.Button(buttons, text=_("Cancelar"), command=root.destroy)
        self.cancel_button.grid(row=0, column=0, padx=(0, px(8)))
        self.install_button = ttk.Button(buttons, text=_("Instalar"), style="Accent.TButton", command=self.start)
        self.install_button.grid(row=0, column=1)
        tema.dark_title_bar(root)
        root.update_idletasks()
        width, height = root.winfo_reqwidth(), root.winfo_reqheight()
        root.geometry(f"+{(root.winfo_screenwidth() - width) // 2}+{(root.winfo_screenheight() - height) // 3}")
        self.pump()

    def px(self, value: float) -> int:
        return max(1, round(value * self.s))

    def choose_dir(self) -> None:
        from tkinter import filedialog

        folder = filedialog.askdirectory(parent=self.root, title=_("Carpeta de instalación"), mustexist=False)
        if folder:
            path = Path(folder)
            self.dir_var.set(str(path if path.name.lower() == "transmuta" else path / "Transmuta"))

    def start(self) -> None:
        if self.exe:
            self.finish()
            return
        self.install_button.state(["disabled"])
        self.cancel_button.state(["disabled"])
        target, desktop, startup = Path(self.dir_var.get()), self.desktop_var.get(), self.startup_var.get()

        def work():
            try:
                exe = install(target, desktop, startup, True, lambda value, text: self.events.put(("progress", value, text)))
                self.events.put(("done", exe, None))
            except Exception as exc:  # noqa: BLE001 - se muestra en la ventana
                self.events.put(("error", str(exc), None))

        threading.Thread(target=work, daemon=True).start()

    def pump(self) -> None:
        try:
            while True:
                kind, value, text = self.events.get_nowait()
                if kind == "progress":
                    self.progress.configure(value=value)
                    self.status_var.set(text)
                elif kind == "done":
                    self.exe = value
                    self.status_var.set(_("Transmuta está instalado en {path}", path=value.parent))
                    self.install_button.configure(text=_("Terminar"))
                    self.install_button.state(["!disabled"])
                elif kind == "error":
                    self.status_var.set(_("Error: {message}", message=value[:200]))
                    self.install_button.state(["!disabled"])
                    self.cancel_button.state(["!disabled"])
        except queue.Empty:
            pass
        self.root.after(60, self.pump)

    def finish(self) -> None:
        if self.launch_var.get() and self.exe:
            subprocess.Popen([str(self.exe)], cwd=str(self.exe.parent), close_fds=True)
        self.root.destroy()


def main() -> int:
    parser = argparse.ArgumentParser(description="Instalador de Transmuta")
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--dir", default="")
    parser.add_argument("--desktop", action="store_true")
    parser.add_argument("--no-startup", action="store_true")
    parser.add_argument("--no-launch", action="store_true")
    parser.add_argument("--no-shortcuts", action="store_true")
    parser.add_argument("--lang", default="", help="es, en, zh o auto")
    args = parser.parse_args()
    # Idioma: el elegido antes en Transmuta (si ya estaba instalado) o el de Windows.
    preference = args.lang or i18n.preference_from_file(setup.user_data_dir() / "config.json")
    i18n.set_language(preference)
    if args.silent:
        target = Path(args.dir) if args.dir else (setup.installed_location() or setup.default_install_dir())
        log = Path(os.environ.get("TEMP", ".")) / "transmuta-setup.log"
        try:
            exe = install(target, args.desktop, not args.no_startup, not args.no_shortcuts)
            log.write_text(f"OK {exe}\n", encoding="utf-8")
            if not args.no_launch:
                subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True)
            return 0
        except Exception as exc:  # noqa: BLE001
            log.write_text(f"ERROR {exc}\n", encoding="utf-8")
            return 1
    import tema
    tema.enable_dpi_awareness()
    tema.use_language(i18n.current())
    import tkinter as tk
    root = tk.Tk()
    InstallerGUI(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
