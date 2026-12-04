"""Instalación y desinstalación de Transmuta (por usuario, sin permisos de administrador).

- Programa: %LOCALAPPDATA%\\Programs\\Transmuta (configurable).
- Datos: %LOCALAPPDATA%\\Transmuta (el instalado no usa la carpeta del programa).
- Accesos: menú Inicio y, opcionalmente, escritorio.
- Entrada en "Aplicaciones instaladas": HKCU\\...\\Uninstall\\Transmuta.
Solo usa la biblioteca estándar, PowerShell (para crear .lnk) y cmd (para borrar al salir).
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import time

from i18n import _

APP_NAME = "Transmuta"
# Identidad de Transmuta en la barra de tareas (la fija app.py para todo el proceso y la llevan sus
# accesos). Hace falta porque los accesos que ancla para apps de la Store abren Transmuta.exe con el
# identificador de esa app, y sin una identidad propia Windows juntaría sus ventanas con las de la app.
APP_USER_MODEL_ID = "Juarman.Transmuta"

_SET_APP_ID = r"""
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace TransmutaLink {
    [StructLayout(LayoutKind.Sequential, Pack = 4)] public struct PropertyKey { public Guid FormatId; public uint PropertyId; }
    [StructLayout(LayoutKind.Explicit, Size = 24)] public struct PropVariant { [FieldOffset(0)] public ushort Type; [FieldOffset(8)] public IntPtr Pointer; }
    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IPropertyStore { void GetCount(out uint c); void GetAt(uint i, out PropertyKey k); void GetValue(ref PropertyKey k, out PropVariant v); void SetValue(ref PropertyKey k, ref PropVariant v); void Commit(); }
    [ComImport, Guid("0000010b-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IPersistFile { void GetClassID(out Guid g); [PreserveSig] int IsDirty(); void Load([MarshalAs(UnmanagedType.LPWStr)] string f, uint m); void Save([MarshalAs(UnmanagedType.LPWStr)] string f, [MarshalAs(UnmanagedType.Bool)] bool r); void SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string f); void GetCurFile([MarshalAs(UnmanagedType.LPWStr)] out string f); }
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")] public class ShellLink { }
    public static class Tool {
        public static void SetAppId(string path, string appId) {
            object link = new ShellLink();
            IPersistFile file = (IPersistFile)link;
            file.Load(path, 2);
            IPropertyStore store = (IPropertyStore)link;
            PropertyKey key = new PropertyKey { FormatId = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), PropertyId = 5 };
            PropVariant value = new PropVariant { Type = 31 };
            value.Pointer = Marshal.StringToCoTaskMemUni(appId);
            try { store.SetValue(ref key, ref value); store.Commit(); file.Save(path, true); }
            finally { Marshal.FreeCoTaskMem(value.Pointer); Marshal.ReleaseComObject(link); }
        }
    }
}
'@
"""
PUBLISHER = "Juarman"
EXE_NAME = "Transmuta.exe"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Transmuta"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def default_install_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Programs" / APP_NAME


def user_data_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME


def start_menu_link() -> Path:
    return Path(os.environ["APPDATA"]) / r"Microsoft\Windows\Start Menu\Programs" / f"{APP_NAME}.lnk"


def desktop_link() -> Path:
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / f"{APP_NAME}.lnk"


def startup_link() -> Path:
    return Path(os.environ["APPDATA"]) / r"Microsoft\Windows\Start Menu\Programs\Startup" / f"{APP_NAME} Watcher.lnk"


def _ps(script: str, timeout: int = 60) -> subprocess.CompletedProcess:
    import base64

    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
                          capture_output=True, text=True, timeout=timeout, creationflags=CREATE_NO_WINDOW)


def _quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def create_shortcut(link: Path, target: Path, arguments: str = "", description: str = "", minimized: bool = False,
                    app_id: str = APP_USER_MODEL_ID) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut(" + _quote(str(link)) + ");"
        f"$s.TargetPath = {_quote(str(target))};"
        f"$s.Arguments = {_quote(arguments)};"
        f"$s.WorkingDirectory = {_quote(str(target.parent))};"
        f"$s.IconLocation = {_quote(str(target) + ',0')};"
        f"$s.Description = {_quote(description)};"
        + ("$s.WindowStyle = 7;" if minimized else "")
        + "$s.Save()\n"
        + (_SET_APP_ID + f"[TransmutaLink.Tool]::SetAppId({_quote(str(link))}, {_quote(app_id)})\n" if app_id else "")
    )
    result = _ps(script)
    if result.returncode != 0 or not link.is_file():
        raise RuntimeError(_("No se pudo crear el acceso {name}: {error}", name=link.name, error=result.stderr.strip()[:300]))


def link_target(link: Path) -> Path | None:
    """Destino de un .lnk (None si no existe o no se puede leer)."""
    if not link.is_file():
        return None
    result = _ps("(New-Object -ComObject WScript.Shell).CreateShortcut(" + _quote(str(link)) + ").TargetPath")
    target = result.stdout.strip()
    return Path(target) if result.returncode == 0 and target else None


def belongs_to(path: Path | None, folder: Path) -> bool:
    if path is None:
        return False
    try:
        path.resolve().relative_to(folder.resolve())
        return True
    except (ValueError, OSError):
        return False


def remove_own_links(install_dir: Path) -> None:
    """Quita accesos que apunten a esta instalación; nunca los de otra copia (p. ej. una portable)."""
    for link in (start_menu_link(), desktop_link(), startup_link()):
        try:
            if belongs_to(link_target(link), install_dir):
                link.unlink()
        except OSError:
            pass


def request_watcher_stop(install_dir: Path) -> None:
    """Pide parar el watcher de los datos de usuario solo si es de esta instalación."""
    status = user_data_dir() / "watcher" / "status.json"
    try:
        import json
        executable = Path(json.loads(status.read_text(encoding="utf-8")).get("executable", ""))
    except (OSError, ValueError):
        return
    if belongs_to(executable, install_dir):
        flag = status.parent / "stop.flag"
        flag.write_text("stop", encoding="utf-8")
        time.sleep(2.5)


def register_uninstall(install_dir: Path, version: str) -> None:
    import winreg

    exe = install_dir / EXE_NAME
    size_kb = sum(f.stat().st_size for f in install_dir.rglob("*") if f.is_file()) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        values = {
            "DisplayName": APP_NAME,
            "DisplayVersion": version,
            "Publisher": PUBLISHER,
            "DisplayIcon": f"{exe},0",
            "InstallLocation": str(install_dir),
            "UninstallString": f'"{exe}" --uninstall',
            "QuietUninstallString": f'"{exe}" --uninstall --silent',
        }
        for name, value in values.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, int(size_kb))
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def unregister_uninstall() -> None:
    import winreg

    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass


def installed_location() -> Path | None:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            return Path(winreg.QueryValueEx(key, "InstallLocation")[0])
    except (ImportError, OSError):
        return None


def stop_processes_in(folder: Path, exclude_pid: int | None = None) -> list[int]:
    """Cierra Transmuta (app y watcher) que se esté ejecutando desde esa carpeta, y solo esa."""
    folder_text = str(folder.resolve()).rstrip("\\") + "\\"
    script = (
        "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith("
        + _quote(folder_text) + ", [StringComparison]::OrdinalIgnoreCase) } | ForEach-Object { $_.ProcessId }"
    )
    result = _ps(script)
    stopped = []
    for line in result.stdout.split():
        if line.isdigit() and int(line) != (exclude_pid or -1):
            subprocess.run(["taskkill", "/PID", line, "/F", "/T"], capture_output=True, creationflags=CREATE_NO_WINDOW)
            stopped.append(int(line))
    if stopped:
        time.sleep(0.8)
    return stopped


def schedule_folder_removal(folder: Path) -> None:
    """Un exe no puede borrar su propia carpeta: lo hace cmd unos segundos después de salir."""
    # Cadena (no lista): con una lista, Python escaparía las comillas como \" y cmd no las entiende.
    command = f'cmd.exe /c ping 127.0.0.1 -n 4 >nul & rmdir /s /q "{folder}"'
    subprocess.Popen(command, cwd=os.environ.get("TEMP", "C:\\"), close_fds=True,
                     creationflags=CREATE_NO_WINDOW | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))


def uninstall(silent: bool = False, keep_data: bool | None = None) -> int:
    """Desinstala la copia instalada desde la que se ejecuta este exe."""
    import sys

    install_dir = Path(sys.executable).resolve().parent
    registered = installed_location()
    if registered is None or registered.resolve() != install_dir:
        message = _("Esta copia de Transmuta no está instalada (es portable): basta con borrar su carpeta.")
        if not silent:
            _message(message, error=True)
        return 2
    if not silent and not _ask(_("Desinstalar Transmuta"), _("¿Quieres desinstalar Transmuta?")):
        return 1
    delete_data = False
    if keep_data is None and not silent:
        delete_data = _ask(
            _("Desinstalar Transmuta"),
            _("¿Borrar también tus ajustes, estilos propios e iconos generados?\n\n"
              "Si los borras, los anclajes vuelven a su icono original. Si los conservas, la barra se queda como está "
              "y Transmuta los recuperará si lo vuelves a instalar."),
        )
    elif keep_data is False:
        delete_data = True

    # Para el watcher de esta instalación (y solo de esta) y cierra sus procesos.
    request_watcher_stop(install_dir)
    stop_processes_in(install_dir, exclude_pid=os.getpid())

    if delete_data:
        try:
            from engine import pinned_links, custom_icon, restore_original
            for link in pinned_links():
                if custom_icon(link) is not None:
                    try:
                        restore_original(link)
                    except Exception:
                        pass
        except Exception:
            pass
        shutil.rmtree(user_data_dir(), ignore_errors=True)

    remove_own_links(install_dir)
    unregister_uninstall()
    if not silent:
        _message(_("Transmuta se ha desinstalado.")
                 + ("" if delete_data else "\n" + _("Tus ajustes siguen en {path}.", path=user_data_dir())))
    schedule_folder_removal(install_dir)
    return 0


def _ask(title: str, text: str) -> bool:
    import ctypes

    return ctypes.windll.user32.MessageBoxW(None, text, title, 0x4 | 0x20 | 0x40000) == 6  # MB_YESNO|ICONQUESTION|TOPMOST


def _message(text: str, error: bool = False) -> None:
    import ctypes

    ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, (0x10 if error else 0x40) | 0x40000)
