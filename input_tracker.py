"""Privacy-first global Windows keyboard activity tracker.

Counts every key on the keyboard independently (aggregate per-key press counts).
Never stores key order, timestamps, or typed text.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass, field
import threading

from keyboard_layout import vk_to_key_id


WH_KEYBOARD_LL = 13

WM_QUIT = 0x0012
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105

LRESULT = ctypes.c_ssize_t
ULONG_PTR = ctypes.c_size_t


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32

_kernel32.GetCurrentThreadId.restype = wintypes.DWORD
_kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
_kernel32.GetModuleHandleW.restype = wintypes.HMODULE

_user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
_user32.SetWindowsHookExW.restype = wintypes.HHOOK

_user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
_user32.CallNextHookEx.restype = LRESULT

_user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
_user32.UnhookWindowsHookEx.restype = wintypes.BOOL

_user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
_user32.GetMessageW.restype = wintypes.BOOL

_user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.TranslateMessage.restype = wintypes.BOOL

_user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.DispatchMessageW.restype = LRESULT

_user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.PostThreadMessageW.restype = wintypes.BOOL


@dataclass
class InputDelta:
    """Aggregate per-key counts accumulated since the last drain."""

    key_counts: dict[str, int] = field(default_factory=dict)
    total_keys: int = 0


class GlobalInputTracker:
    """Thread-safe Windows global keyboard counter with per-key granularity."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._paused = False
        self._running = False

        self._key_counts: dict[str, int] = {}
        self._total_keys = 0
        self._pressed_vks: set[int] = set()

        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._ready_event = threading.Event()
        self._hook_ok = False
        self._error_message: str | None = None

        self._kb_hook: wintypes.HHOOK | None = None
        self._kb_proc: HOOKPROC | None = None

    @property
    def paused(self) -> bool:
        return self._paused

    @paused.setter
    def paused(self, value: bool) -> None:
        with self._lock:
            self._paused = bool(value)
            if self._paused:
                self._pressed_vks.clear()

    @property
    def hook_active(self) -> bool:
        return self._hook_ok and self._running

    @property
    def error_message(self) -> str | None:
        return self._error_message

    def start(self, timeout: float = 2.0) -> bool:
        """Start the background Windows keyboard hook message loop."""
        if self._running:
            return self._hook_ok

        self._ready_event.clear()
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, name="TypingPetsInputHook", daemon=True)
        self._thread.start()
        self._ready_event.wait(timeout=timeout)
        return self._hook_ok

    def stop(self) -> None:
        """Unhook global keyboard listener and stop the message loop thread."""
        self._running = False
        tid = self._thread_id
        if tid:
            _user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self._thread = None
        self._thread_id = None

    def drain(self) -> InputDelta:
        """Return and reset accumulated counts atomically."""
        with self._lock:
            delta = InputDelta(
                key_counts=self._key_counts,
                total_keys=self._total_keys,
            )
            self._key_counts = {}
            self._total_keys = 0
            return delta

    def _on_keyboard(self, n_code: int, w_param: int, l_param: int) -> int:
        if n_code >= 0 and not self._paused:
            kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            vk = int(kb.vkCode)
            if w_param in (WM_KEYDOWN, WM_SYSKEYDOWN):
                key_id = vk_to_key_id(vk)
                with self._lock:
                    if vk not in self._pressed_vks:
                        self._pressed_vks.add(vk)
                        self._total_keys += 1
                        self._key_counts[key_id] = self._key_counts.get(key_id, 0) + 1
                    if len(self._pressed_vks) > 16:
                        self._pressed_vks.clear()
            elif w_param in (WM_KEYUP, WM_SYSKEYUP):
                with self._lock:
                    self._pressed_vks.discard(vk)
        return _user32.CallNextHookEx(self._kb_hook, n_code, w_param, l_param)

    def _run_loop(self) -> None:
        self._thread_id = int(_kernel32.GetCurrentThreadId())
        h_mod = _kernel32.GetModuleHandleW(None)

        self._kb_proc = HOOKPROC(self._on_keyboard)
        self._kb_hook = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._kb_proc, h_mod, 0)

        if not self._kb_hook:
            err = ctypes.GetLastError()
            self._error_message = f"Failed to install keyboard hook (Win32 error {err})."
            self._hook_ok = False
        else:
            self._hook_ok = True
            self._error_message = None

        self._ready_event.set()

        msg = wintypes.MSG()
        while self._running:
            res = _user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if res <= 0:
                break
            _user32.TranslateMessage(ctypes.byref(msg))
            _user32.DispatchMessageW(ctypes.byref(msg))

        if self._kb_hook:
            _user32.UnhookWindowsHookEx(self._kb_hook)
            self._kb_hook = None
        self._running = False
