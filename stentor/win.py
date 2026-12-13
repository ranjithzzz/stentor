"""Windows plumbing: global hotkey hook, active app name, synthetic paste, autostart."""
import ctypes
import os
import sys
import threading
import time
import winreg
from ctypes import wintypes as w

from . import ROOT

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

CTRL, WIN, ESC, V = 0x11, 0x5B, 0x1B, 0x56
LCTRL, RCTRL, LALT, RALT, LSHIFT, RSHIFT, RWIN = 0xA2, 0xA3, 0xA4, 0xA5, 0xA0, 0xA1, 0x5C
NEUTRAL = 0xE8  # Unassigned key. Sending it stops a lone Win or Alt release opening a menu.
OURS = 0x53544E54

HOTKEYS = {
    "Ctrl + Win": [{LCTRL, RCTRL}, {WIN, RWIN}],
    "Right Ctrl": [{RCTRL}],
    "Right Alt": [{RALT}],
    "F9": [{0x78}],
}

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, w.WPARAM, w.LPARAM)


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vk", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class _Union(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("u", _Union)]


user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, w.HINSTANCE, w.DWORD]
user32.SetWindowsHookExW.restype = w.HHOOK
user32.CallNextHookEx.argtypes = [w.HHOOK, ctypes.c_int, w.WPARAM, w.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.SendInput.argtypes = [w.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetForegroundWindow.restype = w.HWND
user32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
kernel32.GetModuleHandleW.restype = w.HMODULE
kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]
kernel32.OpenProcess.restype = w.HANDLE
kernel32.CloseHandle.argtypes = [w.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]


def send_keys(*events, tag=OURS):
    """events: (vk, is_down) pairs."""
    arr = (INPUT * len(events))()
    for item, (vk, down) in zip(arr, events):
        item.type = 1
        item.u.ki = KEYBDINPUT(vk, 0, 0 if down else 2, 0, tag)
    return user32.SendInput(len(events), arr, ctypes.sizeof(INPUT))


def is_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def send_paste():
    """Wait for held modifiers to clear, then press Ctrl+V."""
    held = (LCTRL, RCTRL, LALT, RALT, LSHIFT, RSHIFT, WIN, RWIN)
    deadline = time.monotonic() + 0.8
    while any(map(is_down, held)) and time.monotonic() < deadline:
        time.sleep(0.005)
    stuck = [(vk, False) for vk in held if is_down(vk)]
    if stuck:
        send_keys((NEUTRAL, True), (NEUTRAL, False), *stuck)
    return send_keys((CTRL, True), (V, True), (V, False), (CTRL, False)) == 4


def foreground_app():
    """Executable name of the focused window, without the extension."""
    pid = w.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return ""
    try:
        buf, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return os.path.splitext(os.path.basename(buf.value))[0]
        return ""
    finally:
        kernel32.CloseHandle(handle)


class HotkeyHook(threading.Thread):
    """Calls on_event with 'press', 'release', 'interrupt' or 'escape' from the hook thread."""

    def __init__(self, on_event, hotkey):
        super().__init__(daemon=True, name="hotkey")
        self._emit = on_event
        self.recording = False
        self.error = ""
        self.set_hotkey(hotkey)

    def set_hotkey(self, name):
        self._groups = HOTKEYS[name]
        self._keys = set().union(*self._groups)
        self._down = set()
        self._active = False

    def _handle(self, vk, down):
        """Return True to swallow the key."""
        if vk in self._keys:
            swallow = len(self._groups) == 1 and 0x70 <= vk <= 0x87
            if down:
                self._down.add(vk)
            else:
                self._down.discard(vk)
            full = all(g & self._down for g in self._groups)
            if full and not self._active:
                self._active = True
                send_keys((NEUTRAL, True), (NEUTRAL, False))
                self._emit("press")
            elif self._active and not full:
                self._active = False
                self._emit("release")
            return swallow
        if down and vk == ESC and self.recording:
            self._emit("escape")
            return True
        if down and self._active:
            self._emit("interrupt")
        return False

    def run(self):
        def proc(code, wparam, lparam):
            if code == 0:
                k = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if k.extra != OURS and self._handle(k.vk, wparam in (0x100, 0x104)):
                    return 1
            return user32.CallNextHookEx(None, code, wparam, lparam)

        self._proc = HOOKPROC(proc)
        hook = user32.SetWindowsHookExW(13, self._proc, kernel32.GetModuleHandleW(None), 0)
        if not hook:
            self.error = f"Windows refused the keyboard hook (error {ctypes.get_last_error()})."
            return
        msg = w.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, "Stentor")
            return True
    except OSError:
        return False


def set_autostart(on):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            winreg.SetValueEx(key, "Stentor", 0, winreg.REG_SZ,
                              f'"{exe}" "{ROOT / "stentor.pyw"}" --background')
        else:
            try:
                winreg.DeleteValue(key, "Stentor")
            except FileNotFoundError:
                pass
