from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from paths import app_executable, app_script, data_root, ensure_data_dirs, resource_root
from engine import generate_icon, list_styles, load_apps, patch_lnk, read_config
import i18n

VERSION = "0.5.0"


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
    output = data_root() / "self-test" / "report.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Transmuta")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--uninstall", action="store_true", help="Desinstala la copia instalada con el Setup")
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--delete-data", action="store_true", help="Con --uninstall: borra también los ajustes")
    parser.add_argument("--self-test", action="store_true")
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
