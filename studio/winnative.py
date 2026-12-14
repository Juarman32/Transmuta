"""Llamadas directas a Windows (ctypes, sin PowerShell, sin compilar nada en %TEMP%).

Antes Transmuta usaba PowerShell (con C# compilado al vuelo por Add-Type) para leer y escribir
accesos .lnk, extraer iconos y cerrar procesos. Ese patrón (PowerShell oculto + csc.exe + ficheros en
%TEMP%, lanzado por un programa en segundo plano) es justo lo que los antivirus asocian a malware.
Aquí se hace lo mismo con las API de Windows, en el propio proceso:

- Accesos: IShellLinkW + IPersistFile + IPropertyStore (System.AppUserModel.ID).
- Iconos: PrivateExtractIconsW + GetIconInfo + GetDIBits → PNG con Pillow.
- Procesos: EnumProcesses + QueryFullProcessImageNameW + TerminateProcess.
"""
from __future__ import annotations

import ctypes
from ctypes import POINTER, byref, c_int, c_uint, c_void_p, c_wchar_p, sizeof
import os
from pathlib import Path
import sys

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    from ctypes import wintypes

    _ole32 = ctypes.windll.ole32
    _user32 = ctypes.windll.user32
    _gdi32 = ctypes.windll.gdi32
    _kernel32 = ctypes.windll.kernel32
    _psapi = ctypes.windll.psapi
    _HRESULT = ctypes.HRESULT
    _FUNCTYPE = ctypes.WINFUNCTYPE
    # Firmas explícitas: los handles son punteros de 64 bits y el int por defecto los truncaría.
    _HANDLE = ctypes.c_void_p
    _user32.GetDC.restype = _HANDLE
    _user32.GetDC.argtypes = (_HANDLE,)
    _user32.ReleaseDC.argtypes = (_HANDLE, _HANDLE)
    _user32.DestroyIcon.argtypes = (_HANDLE,)
    _gdi32.DeleteObject.argtypes = (_HANDLE,)
    _kernel32.OpenProcess.restype = _HANDLE
    _kernel32.GetCurrentProcess.restype = _HANDLE
    _kernel32.OpenProcess.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
    _kernel32.CloseHandle.argtypes = (_HANDLE,)
    _kernel32.TerminateProcess.argtypes = (_HANDLE, ctypes.c_uint)
    _kernel32.WaitForSingleObject.argtypes = (_HANDLE, ctypes.c_uint32)
    _kernel32.WaitForSingleObject.restype = ctypes.c_uint32
    _kernel32.QueryFullProcessImageNameW.argtypes = (_HANDLE, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32))
    _ole32.CoInitializeEx.argtypes = (ctypes.c_void_p, ctypes.c_uint32)


class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16), ("Data3", ctypes.c_uint16),
                ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, text: str) -> "GUID":
        import uuid

        value = uuid.UUID(text)
        guid = cls()
        guid.Data1, guid.Data2, guid.Data3 = value.fields[0], value.fields[1], value.fields[2]
        guid.Data4[:] = list(value.bytes[8:])
        return guid


class PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", ctypes.c_uint32)]


class PROPVARIANT(ctypes.Structure):
    # vt + 3 reservados + unión de 16 bytes (24 bytes en x64, 16 en x86)
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("pointer", c_void_p), ("extra", c_void_p)]


if IS_WINDOWS:
    _ole32.CoCreateInstance.restype = _HRESULT
    _ole32.CoCreateInstance.argtypes = (POINTER(GUID), c_void_p, ctypes.c_uint32, POINTER(GUID), POINTER(c_void_p))
    _ole32.PropVariantClear.argtypes = (POINTER(PROPVARIANT),)

CLSID_SHELL_LINK = GUID.parse("00021401-0000-0000-C000-000000000046")
IID_ISHELL_LINK_W = GUID.parse("000214F9-0000-0000-C000-000000000046")
IID_IPERSIST_FILE = GUID.parse("0000010B-0000-0000-C000-000000000046")
IID_IPROPERTY_STORE = GUID.parse("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")
PKEY_APP_USER_MODEL_ID = PROPERTYKEY(GUID.parse("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), 5)
VT_EMPTY, VT_LPWSTR = 0, 31
CLSCTX_INPROC_SERVER = 1
STGM_READ, STGM_READWRITE = 0, 2


class NativeError(RuntimeError):
    pass


def _require_windows() -> None:
    if not IS_WINDOWS:
        raise NativeError("Solo disponible en Windows")


# ---------------------------------------------------------------------- COM mínimo
class _Com:
    """Puntero a interfaz COM con llamadas por índice de vtable."""

    def __init__(self, pointer: c_void_p):
        self.ptr = pointer

    def call(self, index: int, *args, argtypes=(), restype=None):
        vtable = ctypes.cast(self.ptr, POINTER(POINTER(c_void_p))).contents
        prototype = _FUNCTYPE(restype or _HRESULT, c_void_p, *argtypes)
        return prototype(vtable[index])(self.ptr, *args)

    def query(self, iid: GUID) -> "_Com":
        out = c_void_p()
        self.call(0, byref(iid), byref(out), argtypes=(POINTER(GUID), POINTER(c_void_p)))
        return _Com(out)

    def release(self) -> None:
        if self.ptr:
            self.call(2, restype=ctypes.c_ulong)
            self.ptr = c_void_p()


def _com_init() -> None:
    # Cada hilo necesita su propia inicialización; S_FALSE (ya hecha) y RPC_E_CHANGED_MODE no son errores.
    _ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED


# IShellLinkW (índices de vtable tras IUnknown)
_GET_PATH, _GET_DESCRIPTION, _SET_DESCRIPTION = 3, 6, 7
_GET_WORKDIR, _SET_WORKDIR, _GET_ARGS, _SET_ARGS = 8, 9, 10, 11
_GET_HOTKEY, _SET_HOTKEY, _GET_SHOWCMD, _SET_SHOWCMD = 12, 13, 14, 15
_GET_ICON, _SET_ICON, _SET_PATH = 16, 17, 20
# IPersistFile / IPropertyStore
_PF_LOAD, _PF_SAVE = 5, 6
_PS_GET, _PS_SET, _PS_COMMIT = 5, 6, 7


class _ShellLink:
    def __init__(self, path: Path | None = None, write: bool = False):
        _require_windows()
        _com_init()
        pointer = c_void_p()
        _ole32.CoCreateInstance(byref(CLSID_SHELL_LINK), None, CLSCTX_INPROC_SERVER, byref(IID_ISHELL_LINK_W), byref(pointer))
        self.link = _Com(pointer)
        self.file = self.link.query(IID_IPERSIST_FILE)
        self.store: _Com | None = None
        if path is not None:
            self.file.call(_PF_LOAD, c_wchar_p(str(path)), STGM_READWRITE if write else STGM_READ,
                           argtypes=(c_wchar_p, ctypes.c_uint32))

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        for item in (self.store, self.file, self.link):
            if item is not None:
                try:
                    item.release()
                except OSError:
                    pass

    def _text(self, index: int, size: int = 1024) -> str:
        buffer = ctypes.create_unicode_buffer(size)
        try:
            self.link.call(index, buffer, size, argtypes=(c_wchar_p, c_int))
        except OSError:
            return ""
        return buffer.value

    def properties(self) -> _Com:
        if self.store is None:
            self.store = self.link.query(IID_IPROPERTY_STORE)
        return self.store

    # lectura
    def path(self) -> str:
        buffer = ctypes.create_unicode_buffer(1024)
        try:
            # WIN32_FIND_DATAW opcional (NULL); flags 0 = ruta larga normal
            self.link.call(_GET_PATH, buffer, 1024, None, 0, argtypes=(c_wchar_p, c_int, c_void_p, ctypes.c_uint32))
        except OSError:
            return ""
        return buffer.value

    def icon(self) -> tuple[str, int]:
        buffer = ctypes.create_unicode_buffer(1024)
        index = c_int(0)
        try:
            self.link.call(_GET_ICON, buffer, 1024, byref(index), argtypes=(c_wchar_p, c_int, POINTER(c_int)))
        except OSError:
            return "", 0
        return buffer.value, index.value

    def hotkey(self) -> int:
        value = ctypes.c_uint16(0)
        try:
            self.link.call(_GET_HOTKEY, byref(value), argtypes=(POINTER(ctypes.c_uint16),))
        except OSError:
            return 0
        return value.value

    def show_cmd(self) -> int:
        value = c_int(1)
        try:
            self.link.call(_GET_SHOWCMD, byref(value), argtypes=(POINTER(c_int),))
        except OSError:
            return 1
        return value.value

    def app_id(self) -> str:
        try:
            store = self.properties()
        except OSError:
            return ""
        value = PROPVARIANT()
        try:
            store.call(_PS_GET, byref(PKEY_APP_USER_MODEL_ID), byref(value), argtypes=(POINTER(PROPERTYKEY), POINTER(PROPVARIANT)))
        except OSError:
            return ""
        try:
            return ctypes.wstring_at(value.pointer) if value.vt == VT_LPWSTR and value.pointer else ""
        finally:
            _ole32.PropVariantClear(byref(value))

    # escritura
    def set_text(self, index: int, value: str) -> None:
        self.link.call(index, c_wchar_p(value), argtypes=(c_wchar_p,))

    def set_icon(self, path: str, index: int) -> None:
        self.link.call(_SET_ICON, c_wchar_p(path), index, argtypes=(c_wchar_p, c_int))

    def set_show_cmd(self, value: int) -> None:
        self.link.call(_SET_SHOWCMD, value, argtypes=(c_int,))

    def set_app_id(self, app_id: str) -> None:
        store = self.properties()
        value = PROPVARIANT()
        buffer = ctypes.create_unicode_buffer(app_id)
        value.vt = VT_LPWSTR if app_id else VT_EMPTY
        value.pointer = ctypes.addressof(buffer) if app_id else None
        store.call(_PS_SET, byref(PKEY_APP_USER_MODEL_ID), byref(value), argtypes=(POINTER(PROPERTYKEY), POINTER(PROPVARIANT)))
        store.call(_PS_COMMIT)

    def save(self, path: Path) -> None:
        self.file.call(_PF_SAVE, c_wchar_p(str(path)), True, argtypes=(c_wchar_p, wintypes.BOOL))


def read_shortcut(link: Path) -> dict:
    """Los mismos campos que daba WScript.Shell.CreateShortcut (y el AppUserModelID)."""
    link = Path(link)
    if not link.is_file():
        raise NativeError(f"Falta el acceso {link}")
    with _ShellLink(link) as shell:
        icon_path, icon_index = shell.icon()
        return {
            "Name": link.stem,
            "Link": str(link),
            "Target": os.path.expandvars(shell.path()),
            "Arguments": shell._text(_GET_ARGS, 8192),
            "IconLocation": f"{os.path.expandvars(icon_path)},{icon_index}",
            "WorkingDirectory": os.path.expandvars(shell._text(_GET_WORKDIR)),
            "Description": shell._text(_GET_DESCRIPTION),
            "Hotkey": shell.hotkey(),
            "WindowStyle": shell.show_cmd(),
            "AppUserModelID": shell.app_id(),
        }


def write_shortcut(link: Path, target: Path | str, arguments: str = "", working_directory: str | None = None,
                   icon: tuple[str, int] | None = None, description: str = "", show_cmd: int = 1,
                   app_id: str = "") -> Path:
    """Crea (o reemplaza) un acceso .lnk y lo comprueba."""
    link = Path(link)
    link.parent.mkdir(parents=True, exist_ok=True)
    target = str(target)
    working = str(Path(target).parent) if working_directory is None else working_directory
    with _ShellLink() as shell:
        shell.set_text(_SET_PATH, target)
        shell.set_text(_SET_ARGS, arguments)
        shell.set_text(_SET_WORKDIR, working)
        shell.set_text(_SET_DESCRIPTION, description)
        if icon is not None:
            shell.set_icon(str(icon[0]), int(icon[1]))
        shell.set_show_cmd(show_cmd)
        if app_id:
            shell.set_app_id(app_id)
        shell.save(link)
    check = read_shortcut(link)
    if os.path.normcase(check["Target"]) != os.path.normcase(os.path.expandvars(target)) or check["Arguments"] != arguments:
        raise NativeError(f"El acceso {link.name} no quedó como se esperaba")
    if app_id and check["AppUserModelID"] != app_id:
        raise NativeError(f"No se pudo guardar el identificador del acceso {link.name}")
    return link


def set_shortcut_app_id(link: Path, app_id: str) -> None:
    with _ShellLink(Path(link), write=True) as shell:
        shell.set_app_id(app_id)
        shell.save(Path(link))


def shortcut_target(link: Path) -> Path | None:
    try:
        target = read_shortcut(link)["Target"]
    except (NativeError, OSError):
        return None
    return Path(target) if target else None


# ---------------------------------------------------------------------- iconos
class _ICONINFO(ctypes.Structure):
    _fields_ = [("fIcon", ctypes.c_int), ("xHotspot", ctypes.c_uint32), ("yHotspot", ctypes.c_uint32),
                ("hbmMask", c_void_p), ("hbmColor", c_void_p)]


class _BITMAP(ctypes.Structure):
    _fields_ = [("bmType", ctypes.c_long), ("bmWidth", ctypes.c_long), ("bmHeight", ctypes.c_long),
                ("bmWidthBytes", ctypes.c_long), ("bmPlanes", ctypes.c_uint16), ("bmBitsPixel", ctypes.c_uint16),
                ("bmBits", c_void_p)]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                ("biPlanes", ctypes.c_uint16), ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_long), ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", ctypes.c_uint32), ("biClrImportant", ctypes.c_uint32)]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", ctypes.c_uint32 * 3)]


def _bitmap_bgra(bitmap: int, width: int, height: int) -> bytes:
    info = _BITMAPINFO()
    info.bmiHeader.biSize = sizeof(_BITMAPINFOHEADER)
    info.bmiHeader.biWidth = width
    info.bmiHeader.biHeight = -height  # de arriba abajo
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    buffer = ctypes.create_string_buffer(width * height * 4)
    dc = _user32.GetDC(None)
    try:
        _gdi32.GetDIBits.argtypes = (c_void_p, c_void_p, c_uint, c_uint, c_void_p, POINTER(_BITMAPINFO), c_uint)
        lines = _gdi32.GetDIBits(dc, c_void_p(bitmap), 0, height, buffer, byref(info), 0)
    finally:
        _user32.ReleaseDC(None, dc)
    if lines != height:
        raise NativeError("GetDIBits falló")
    return buffer.raw


def hicon_to_image(handle: int):
    """HICON → imagen RGBA de Pillow (respeta la transparencia; iconos antiguos usan la máscara)."""
    from PIL import Image

    info = _ICONINFO()
    _user32.GetIconInfo.argtypes = (c_void_p, POINTER(_ICONINFO))
    if not _user32.GetIconInfo(c_void_p(handle), byref(info)):
        raise NativeError("GetIconInfo falló")
    try:
        if not info.hbmColor:
            raise NativeError("Icono monocromo")
        bitmap = _BITMAP()
        _gdi32.GetObjectW.argtypes = (c_void_p, c_int, c_void_p)
        _gdi32.GetObjectW(c_void_p(info.hbmColor), sizeof(_BITMAP), byref(bitmap))
        width, height = bitmap.bmWidth, abs(bitmap.bmHeight)
        color = bytearray(_bitmap_bgra(info.hbmColor, width, height))
        if not any(color[3::4]) and info.hbmMask:
            mask = _bitmap_bgra(info.hbmMask, width, height)
            color[3::4] = bytes(0 if value else 255 for value in mask[0::4])
        return Image.frombuffer("RGBA", (width, height), bytes(color), "raw", "BGRA", 0, 1).copy()
    finally:
        for handle_bitmap in (info.hbmColor, info.hbmMask):
            if handle_bitmap:
                _gdi32.DeleteObject(c_void_p(handle_bitmap))


def extract_icon_image(path: Path | str, index: int = 0, size: int = 256):
    """Icono número `index` de un .exe/.dll/.ico, al tamaño pedido (o None si no tiene)."""
    _require_windows()
    handles = (c_void_p * 1)()
    ids = (ctypes.c_uint * 1)()
    _user32.PrivateExtractIconsW.argtypes = (c_wchar_p, c_int, c_int, c_int, c_void_p, c_void_p, c_uint, c_uint)
    _user32.PrivateExtractIconsW.restype = c_uint
    count = _user32.PrivateExtractIconsW(str(path), int(index), size, size, handles, ids, 1, 0)
    if count in (0, 0xFFFFFFFF) or not handles[0]:
        return None
    try:
        return hicon_to_image(handles[0])
    finally:
        _user32.DestroyIcon(c_void_p(handles[0]))


def save_icon_png(source: Path | str, png: Path, index: int = 0, size: int = 256) -> bool:
    """Guarda en PNG el icono de un ejecutable, librería, .ico o imagen. False si no hay icono."""
    from PIL import Image

    source = Path(source)
    png = Path(png)
    if not source.is_file():
        return False
    png.parent.mkdir(parents=True, exist_ok=True)
    try:
        if source.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp", ".webp"):
            with Image.open(source) as image:
                image = image.convert("RGBA")
                image.thumbnail((size, size), Image.LANCZOS)
                canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                canvas.paste(image, ((size - image.width) // 2, (size - image.height) // 2), image)
                canvas.save(png)
            return True
        image = extract_icon_image(source, index, size)
    except (OSError, ValueError, NativeError):
        return False
    if image is None:
        return False
    image.save(png)
    return True


# ---------------------------------------------------------------------- procesos
PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000


def process_path(pid: int) -> Path | None:
    _require_windows()
    handle = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return None
    try:
        size = ctypes.c_uint32(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        if _kernel32.QueryFullProcessImageNameW(handle, 0, buffer, byref(size)):
            return Path(buffer.value)
        return None
    finally:
        _kernel32.CloseHandle(handle)


def process_ids() -> list[int]:
    _require_windows()
    count = 4096
    while True:
        array = (ctypes.c_uint32 * count)()
        needed = ctypes.c_uint32(0)
        if not _psapi.EnumProcesses(array, sizeof(array), byref(needed)):
            return []
        if needed.value < sizeof(array):
            return [pid for pid in array[: needed.value // 4] if pid]
        count *= 2


def processes_in(folder: Path) -> list[tuple[int, Path]]:
    """Procesos cuyo ejecutable está dentro de esa carpeta."""
    try:
        root = Path(folder).resolve()
    except OSError:
        return []
    found = []
    for pid in process_ids():
        path = process_path(pid)
        if path is None:
            continue
        try:
            if root == path.resolve().parent or root in path.resolve().parents:
                found.append((pid, path))
        except OSError:
            continue
    return found


def terminate(pid: int, wait_ms: int = 3000) -> bool:
    _require_windows()
    handle = _kernel32.OpenProcess(PROCESS_TERMINATE | SYNCHRONIZE, False, int(pid))
    if not handle:
        return False
    try:
        ok = bool(_kernel32.TerminateProcess(handle, 1))
        _kernel32.WaitForSingleObject(handle, wait_ms)
        return ok
    finally:
        _kernel32.CloseHandle(handle)


class _MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_uint32), ("PageFaultCount", ctypes.c_uint32), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


def memory_mb(pid: int | None = None) -> float | None:
    """Memoria en uso (conjunto de trabajo) del proceso, en MB."""
    if not IS_WINDOWS:
        return None
    handle = _kernel32.GetCurrentProcess() if pid is None else _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return None
    try:
        counters = _MEMORY_COUNTERS()
        counters.cb = sizeof(counters)
        _psapi.GetProcessMemoryInfo.argtypes = (c_void_p, POINTER(_MEMORY_COUNTERS), ctypes.c_uint32)
        if not _psapi.GetProcessMemoryInfo(handle, byref(counters), counters.cb):
            return None
        return round(counters.WorkingSetSize / 1048576, 1)
    finally:
        if pid is not None:
            _kernel32.CloseHandle(handle)


def is_running(pid: int) -> bool:
    if not IS_WINDOWS:
        return False
    handle = _kernel32.OpenProcess(SYNCHRONIZE, False, int(pid))
    if not handle:
        return False
    try:
        return _kernel32.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT: sigue vivo
    finally:
        _kernel32.CloseHandle(handle)


# ---------------------------------------------------------------------- comprobación
def self_test() -> list[str]:
    """Prueba de ida y vuelta en una carpeta temporal (la usa --self-test)."""
    import tempfile

    problems = []
    with tempfile.TemporaryDirectory(prefix="transmuta-test-") as folder:
        folder = Path(folder)
        target = Path(os.environ.get("WINDIR", r"C:\Windows")) / "notepad.exe"
        link = folder / "Prueba.lnk"
        try:
            write_shortcut(link, target, "--hola mundo", icon=(str(target), 0), description="Prueba", show_cmd=7,
                           app_id="Transmuta.Prueba")
            info = read_shortcut(link)
            expected = {"Arguments": "--hola mundo", "Description": "Prueba", "WindowStyle": 7,
                        "AppUserModelID": "Transmuta.Prueba"}
            for key, value in expected.items():
                if info.get(key) != value:
                    problems.append(f"lnk {key}: {info.get(key)!r} != {value!r}")
            if os.path.normcase(info["Target"]) != os.path.normcase(str(target)):
                problems.append(f"lnk Target: {info['Target']!r}")
            set_shortcut_app_id(link, "Transmuta.Otra")
            if read_shortcut(link)["AppUserModelID"] != "Transmuta.Otra":
                problems.append("lnk AppUserModelID no se actualiza")
        except Exception as exc:  # noqa: BLE001
            problems.append(f"lnk: {exc}")
        try:
            png = folder / "icono.png"
            if not save_icon_png(Path(os.environ.get("WINDIR", r"C:\Windows")) / "explorer.exe", png):
                problems.append("icono: no se extrajo")
            else:
                from PIL import Image

                with Image.open(png) as image:
                    if image.size[0] < 32 or image.getextrema()[3][1] == 0:
                        problems.append(f"icono: imagen vacía {image.size}")
        except Exception as exc:  # noqa: BLE001
            problems.append(f"icono: {exc}")
        try:
            own = process_path(os.getpid())
            if own is None or not any(pid == os.getpid() for pid, _path in processes_in(own.parent)):
                problems.append("procesos: no se encuentra el propio proceso")
        except Exception as exc:  # noqa: BLE001
            problems.append(f"procesos: {exc}")
    return problems
