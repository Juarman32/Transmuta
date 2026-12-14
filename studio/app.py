from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--open-app":
    # Lanzador de los accesos que ancla Transmuta para las apps de la Store: abre la app y termina.
    # Va antes de cargar nada más para que sea instantáneo.
    import os
    import re as _re

    if _re.fullmatch(r"[\w.\-]+![\w.\-]+", sys.argv[2]):
        os.startfile("shell:AppsFolder\\" + sys.argv[2])  # type: ignore[attr-defined]
    sys.exit(0)

from paths import app_executable, app_script, data_root, ensure_data_dirs, resource_root
from engine import generate_icon, list_styles, load_apps, patch_lnk, read_config
import i18n

VERSION = "0.6.1"


def cli_command(*arguments: str) -> list[str]:
    if getattr(sys, "frozen", False):
        return [str(app_executable()), *arguments]
    return [sys.executable, str(app_script()), *arguments]


def emit(text: str) -> None:
    """Conserva la salida CLI incluso si el subsistema GUI no muestra stdout."""
    print(text)
    ensure_data_dirs()
    (data_root() / "cli-output.txt").write_text(text, encoding="utf-8")


def self_test() -> dict:
    """Ejecuta un flujo real con recursos empaquetados y valida los cinco estilos."""
    ensure_data_dirs()
    apps = load_apps()
    app = apps[0] if apps else {"Name": "Transmuta", "OriginalPath": ""}
    results = []
    for style in list_styles():
        ico = data_root() / "self-test" / style["id"] / "sample.ico"
        png = data_root() / "self-test" / style["id"] / "sample.png"
        results.append(generate_icon(app["Name"], app["OriginalPath"], style["id"], ico, png))
    report = {"version": VERSION, "styles": len(results), "results": results, "resource_root": str(resource_root()), "data_root": str(data_root())}
    if sys.platform == "win32":
        import winnative

        report["native"] = winnative.self_test()  # [] = accesos, iconos y procesos funcionan sin PowerShell
        report["native"] += apply_test(results[0]["ico"] if results else "")
    output = data_root() / "self-test" / "report.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def apply_test(icon: str) -> list[str]:
    """Aplica un icono a un acceso de prueba (no anclado) con el mismo camino que la barra: copia de
    seguridad, parche, comprobación. Devuelve los problemas encontrados."""
    import shutil
    import tempfile
    import winnative
    from engine import apply_icon, custom_icon

    problems = []
    with tempfile.TemporaryDirectory(prefix="transmuta-apply-") as folder:
        link = Path(folder) / "Transmuta prueba.lnk"
        backup = ""
        try:
            notepad = Path(os.environ.get("WINDIR", r"C:\Windows")) / "notepad.exe"
            winnative.write_shortcut(link, notepad, "", icon=(str(notepad), 0), description="Prueba")
            backup = apply_icon(link, Path(icon))
            if custom_icon(link) is None or os.path.normcase(str(custom_icon(link))) != os.path.normcase(icon):
                problems.append(f"aplicar: icono {custom_icon(link)}")
            if not (Path(backup) / "original.lnk").is_file():
                problems.append("aplicar: sin copia de seguridad")
        except Exception as exc:  # noqa: BLE001
            problems.append(f"aplicar: {exc}")
        finally:
            if backup:
                shutil.rmtree(backup, ignore_errors=True)
    return problems


def set_process_app_id() -> None:
    """Fija la identidad de Transmuta en la barra de tareas (ver setup_support.APP_USER_MODEL_ID)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from setup_support import APP_USER_MODEL_ID

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except (AttributeError, OSError, ImportError):
        pass


def main() -> None:
    set_process_app_id()
    parser = argparse.ArgumentParser(description="Transmuta")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--uninstall", action="store_true", help="Desinstala la copia instalada con el Setup")
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--delete-data", action="store_true", help="Con --uninstall: borra también los ajustes")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--install-startup", action="store_true", help="Arranca el watcher al iniciar Windows")
    parser.add_argument("--stop-all", action="store_true",
                        help="Cierra el watcher y la app de esta carpeta (lo usa el instalador); con --delete-data borra también los ajustes")
    parser.add_argument("--scan", action="store_true", help="Escanea las aplicaciones del equipo (inventario e iconos)")
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--watch-once", action="store_true")
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--patch-lnk", nargs=3, metavar=("ORIGINAL", "ICON", "OUTPUT"))
    parser.add_argument("--name", default="App")
    parser.add_argument("--original", default="")
    parser.add_argument("--style", default="mono-dark")
    parser.add_argument("--mask", default="", help="Fuerza una silueta: silueta, claro, oscuro, contorno, monograma…")
    parser.add_argument("--ico", type=Path)
    parser.add_argument("--png", type=Path)
    args = parser.parse_args()
    try:
        i18n.set_language(read_config().get("language"))
    except Exception:  # noqa: BLE001 - sin ajustes legibles se usa el idioma de Windows
        i18n.set_language("auto")
    if args.uninstall:
        import setup_support
        sys.exit(setup_support.uninstall(silent=args.silent, keep_data=False if args.delete_data else None))
    if args.stop_all:
        import setup_support
        setup_support.prepare_uninstall(app_executable().parent, delete_data=args.delete_data, remove_links=False)
        return
    if args.version:
        emit(f"Transmuta {VERSION}")
        return
    if args.patch_lnk:
        patch_lnk(*(Path(value) for value in args.patch_lnk))
        return
    if args.generate:
        if not args.ico or not args.png:
            parser.error("--generate requiere --ico y --png")
        result = generate_icon(args.name, args.original, args.style, args.ico, args.png, args.mask)
        emit(json.dumps(result, ensure_ascii=False))
        return
    if args.install_startup:
        from engine import install_startup
        emit(f"STARTUP_INSTALL_OK={install_startup()}")
        return
    if args.scan:
        from engine import scan_inventory
        apps = scan_inventory(data_root() / "scan")
        with_icon = sum(1 for app in apps if app.get("OriginalPath"))
        emit(f"SCAN_OK apps={len(apps)} iconos={with_icon} juegos={sum(1 for app in apps if app.get('Kind') == 'game')}")
        return
    if args.self_test:
        emit(json.dumps(self_test(), ensure_ascii=False, indent=2))
        return
    if args.watch or args.watch_once:
        import watcher
        watcher.run(once=args.watch_once)
        return
    import tema
    tema.enable_dpi_awareness()
    tema.use_language(i18n.current())
    import tkinter as tk
    from gui import StudioGUI
    root = tk.Tk()
    StudioGUI(root, probe=args.probe, version=VERSION)
    root.mainloop()


if __name__ == "__main__":
    main()
