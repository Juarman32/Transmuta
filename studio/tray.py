"""Icono de bandeja del watcher con ctypes puro (sin pystray ni pywin32).

Hilo propio con ventana oculta y bucle de mensajes. Desde el hilo del watcher solo se llama a
notify(), set_tooltip() y close(), que son seguras porque Shell_NotifyIcon y PostMessage no
dependen del hilo que creó la ventana.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes as w
from pathlib import Path
import subprocess
import threading

from engine import read_config, update_config
from i18n import _
from paths import app_executable, resource_root

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

WM_DESTROY, WM_CLOSE, WM_COMMAND, WM_USER = 0x0002, 0x0010, 0x0111, 0x0400
WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP, WM_CONTEXTMENU = 0x0202, 0x0203, 0x0205, 0x007B
WM_TRAY = WM_USER + 20
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
NIIF_USER, NIIF_NOSOUND, NIIF_LARGE_ICON = 0x4, 0x10, 0x20
MF_STRING, MF_SEPARATOR, MF_CHECKED, MF_GRAYED = 0x0, 0x800, 0x8, 0x1
TPM_RIGHTBUTTON, TPM_RETURNCMD, TPM_NONOTIFY = 0x2, 0x100, 0x80
IMAGE_ICON, LR_LOADFROMFILE, LR_DEFAULTSIZE = 1, 0x10, 0x40
CMD_OPEN, CMD_PAUSE, CMD_NOTIFY, CMD_EXIT = 1, 2, 3, 9


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", w.HINSTANCE), ("hIcon", w.HICON), ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH),
                ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT), ("uCallbackMessage", w.UINT),
                ("hIcon", w.HICON), ("szTip", w.WCHAR * 128), ("dwState", w.DWORD), ("dwStateMask", w.DWORD),
                ("szInfo", w.WCHAR * 256), ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", w.HICON)]


def _api():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        (user32, "DefWindowProcW"): ([w.HWND, w.UINT, w.WPARAM, w.LPARAM], LRESULT),
        (user32, "RegisterClassW"): ([ctypes.POINTER(WNDCLASSW)], w.ATOM),
        (user32, "UnregisterClassW"): ([w.LPCWSTR, w.HINSTANCE], w.BOOL),
        (user32, "CreateWindowExW"): ([w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID], w.HWND),
        (user32, "DestroyWindow"): ([w.HWND], w.BOOL),
        (user32, "GetMessageW"): ([ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT], ctypes.c_int),
        (user32, "TranslateMessage"): ([ctypes.POINTER(w.MSG)], w.BOOL),
        (user32, "DispatchMessageW"): ([ctypes.POINTER(w.MSG)], LRESULT),
        (user32, "PostMessageW"): ([w.HWND, w.UINT, w.WPARAM, w.LPARAM], w.BOOL),
        (user32, "PostQuitMessage"): ([ctypes.c_int], None),
        (user32, "RegisterWindowMessageW"): ([w.LPCWSTR], w.UINT),
        (user32, "LoadImageW"): ([w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT], w.HANDLE),
        (user32, "LoadIconW"): ([w.HINSTANCE, w.LPVOID], w.HICON),
        (user32, "DestroyIcon"): ([w.HICON], w.BOOL),
        (user32, "CreatePopupMenu"): ([], w.HMENU),
        (user32, "AppendMenuW"): ([w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR], w.BOOL),
        (user32, "SetMenuDefaultItem"): ([w.HMENU, w.UINT, w.UINT], w.BOOL),
        (user32, "TrackPopupMenu"): ([w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.LPVOID], ctypes.c_int),
        (user32, "DestroyMenu"): ([w.HMENU], w.BOOL),
        (user32, "GetCursorPos"): ([ctypes.POINTER(w.POINT)], w.BOOL),
        (user32, "SetForegroundWindow"): ([w.HWND], w.BOOL),
        (shell32, "Shell_NotifyIconW"): ([w.DWORD, ctypes.POINTER(NOTIFYICONDATAW)], w.BOOL),
        (kernel32, "GetModuleHandleW"): ([w.LPCWSTR], w.HMODULE),
    }
    for (dll, name), (argtypes, restype) in signatures.items():
        function = getattr(dll, name)
        function.argtypes, function.restype = argtypes, restype
    return user32, shell32, kernel32


class Tray(threading.Thread):
    def __init__(self, stop_event: threading.Event, command_builder):
        super().__init__(name="TransmutaTray", daemon=True)
        self.stop_event = stop_event
        self.command_builder = command_builder
        self.paused = False
        self.hwnd = None
        self.hicon = None
        self.tooltip = "Transmuta"
        self.ready = threading.Event()
        self.lock = threading.Lock()
        self.user32, self.shell32, self.kernel32 = _api()
        self._proc = WNDPROC(self._wndproc)  # referencia viva: si se libera, Windows llama a memoria inválida
        self._taskbar_created = self.user32.RegisterWindowMessageW("TaskbarCreated")

    # ------------------------------------------------------------------ hilo de la ventana
    def run(self) -> None:
        instance = self.kernel32.GetModuleHandleW(None)
        self.class_name = "TransmutaTrayWindow"
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = instance
        wc.lpszClassName = self.class_name
        self.user32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = self.user32.CreateWindowExW(0, self.class_name, "Transmuta watcher", 0, 0, 0, 0, 0, None, None, instance, None)
        self.hicon = self._load_icon()
        self._notify_icon(NIM_ADD, NIF_MESSAGE | NIF_ICON | NIF_TIP)
        self.ready.set()
        msg = w.MSG()
        while self.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            self.user32.TranslateMessage(ctypes.byref(msg))
            self.user32.DispatchMessageW(ctypes.byref(msg))
        self.user32.UnregisterClassW(self.class_name, instance)

    def _load_icon(self):
        for candidate in (resource_root() / "assets" / "studio.ico", app_executable().parent / "studio.ico"):
            if Path(candidate).is_file():
                handle = self.user32.LoadImageW(None, str(candidate), IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
                if handle:
                    return handle
        return self.user32.LoadIconW(None, ctypes.c_void_p(32512))  # IDI_APPLICATION

    def _data(self, flags: int) -> NOTIFYICONDATAW:
        data = NOTIFYICONDATAW()
        data.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        data.hWnd = self.hwnd
        data.uID = 1
        data.uFlags = flags
        data.uCallbackMessage = WM_TRAY
        data.hIcon = self.hicon
        data.szTip = self.tooltip[:127]
        return data

    def _notify_icon(self, message: int, flags: int) -> None:
        if self.hwnd:
            with self.lock:
                self.shell32.Shell_NotifyIconW(message, ctypes.byref(self._data(flags)))

    def _wndproc(self, hwnd, message, wparam, lparam):
        try:
            if message == WM_TRAY:
                event = lparam & 0xFFFF
                if event in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._menu()
                elif event == WM_LBUTTONDBLCLK:
                    self.open_studio()
                return 0
            if message == self._taskbar_created:  # Explorer se reinició: hay que volver a añadir el icono
                self._notify_icon(NIM_ADD, NIF_MESSAGE | NIF_ICON | NIF_TIP)
                return 0
            if message == WM_CLOSE:
                self._notify_icon(NIM_DELETE, 0)
                self.user32.DestroyWindow(hwnd)
                return 0
            if message == WM_DESTROY:
                self.user32.PostQuitMessage(0)
                return 0
        except Exception:
            pass
        return self.user32.DefWindowProcW(hwnd, message, wparam, lparam)

    def _menu(self) -> None:
        notifications = bool(read_config().get("notifications", True))
        menu = self.user32.CreatePopupMenu()
        self.user32.AppendMenuW(menu, MF_STRING, CMD_OPEN, _("Abrir Transmuta"))
        self.user32.AppendMenuW(menu, MF_STRING, CMD_PAUSE, _("Reanudar watcher") if self.paused else _("Pausar watcher"))
        self.user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if notifications else 0), CMD_NOTIFY, _("Avisos al aplicar iconos"))
        self.user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        self.user32.AppendMenuW(menu, MF_STRING, CMD_EXIT, _("Cerrar el watcher"))
        self.user32.SetMenuDefaultItem(menu, CMD_OPEN, 0)
        point = w.POINT()
        self.user32.GetCursorPos(ctypes.byref(point))
        self.user32.SetForegroundWindow(self.hwnd)  # sin esto el menú no se cierra al hacer clic fuera
        command = self.user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY, point.x, point.y, 0, self.hwnd, None)
        self.user32.DestroyMenu(menu)
        if command == CMD_OPEN:
            self.open_studio()
        elif command == CMD_PAUSE:
            self.paused = not self.paused
            self.set_tooltip("Transmuta · " + _("en pausa") if self.paused else "Transmuta")
        elif command == CMD_NOTIFY:
            update_config(notifications=not notifications)
        elif command == CMD_EXIT:
            self.stop_event.set()

    def open_studio(self) -> None:
        try:
            subprocess.Popen(self.command_builder(), close_fds=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError:
            pass

    # ------------------------------------------------------------------ API para el watcher
    def set_tooltip(self, text: str) -> None:
        if text != self.tooltip:
            self.tooltip = text
            self._notify_icon(NIM_MODIFY, NIF_TIP)

    def notify(self, title: str, text: str) -> None:
        if not self.hwnd or not read_config().get("notifications", True):
            return
        data = self._data(NIF_INFO)
        data.szInfoTitle = title[:63]
        data.szInfo = (text or " ")[:255]
        data.dwInfoFlags = NIIF_USER | NIIF_LARGE_ICON | NIIF_NOSOUND
        data.hBalloonIcon = self.hicon
        with self.lock:
            self.shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(data))

    def close(self) -> None:
        if self.hwnd:
            self.user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
            self.join(timeout=3)
