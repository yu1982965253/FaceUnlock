"""锁屏/解锁事件监听：轮询会话锁定状态（每秒一次，简单可靠）。

检测原理（已在本机实测验证）：
  - Windows 锁定时，输入桌面被切换为安全桌面（Winlogon），普通进程调用
    OpenInputDesktop 会失败（ACCESS_DENIED），或读到的桌面名不再是 "Default"。
  - WTS SessionFlags（早期方法）在本机实测始终为 0，不可用，仅作兜底。
"""
from __future__ import annotations

import ctypes
import threading
import time
from ctypes import wintypes

from .config import log

WTSSessionInfoEx = 24
WTS_SESSIONSTATE_LOCK = 0x1
DESKTOP_READOBJECTS = 0x0100
UOI_NAME = 2

_WTSAPI = ctypes.windll.wtsapi32
_KERNEL32 = ctypes.windll.kernel32
_USER32 = ctypes.windll.user32

_WTSAPI.WTSQuerySessionInformationW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
    ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD),
]
_WTSAPI.WTSQuerySessionInformationW.restype = wintypes.BOOL
_WTSAPI.WTSFreeMemory.argtypes = [ctypes.c_void_p]

_USER32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_USER32.OpenInputDesktop.restype = wintypes.HANDLE
_USER32.GetUserObjectInformationW.argtypes = [
    wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID,
    wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
]
_USER32.GetUserObjectInformationW.restype = wintypes.BOOL
_USER32.CloseDesktop.argtypes = [wintypes.HANDLE]
_USER32.CloseDesktop.restype = wintypes.BOOL


class WTS_SESSIONINFOEXW(ctypes.Structure):
    _fields_ = [
        ("SessionId", wintypes.DWORD),
        ("WinStationName", wintypes.WCHAR * 32),
        ("State", wintypes.DWORD),
        ("SessionFlags", wintypes.DWORD),
        ("UserName", wintypes.WCHAR * 20),
        ("DomainName", wintypes.WCHAR * 17),
        ("ConnectTime", ctypes.c_longlong),
        ("DisconnectTime", ctypes.c_longlong),
        ("LastInputTime", ctypes.c_longlong),
        ("LogonTime", ctypes.c_longlong),
    ]


def _locked_by_desktop():
    """输入桌面法：True=锁定, False=未锁定, None=无法判断。"""
    try:
        hdesk = _USER32.OpenInputDesktop(0, False, DESKTOP_READOBJECTS)
        if not hdesk:
            # 打不开输入桌面 → 处于安全桌面（锁屏/登录界面/UAC）
            return True
        try:
            buf = ctypes.create_unicode_buffer(64)
            needed = wintypes.DWORD()
            if _USER32.GetUserObjectInformationW(hdesk, UOI_NAME, buf, 128, ctypes.byref(needed)):
                return buf.value != "Default"
            return True
        finally:
            _USER32.CloseDesktop(hdesk)
    except Exception:
        return None


def _locked_by_flags():
    """SessionFlags 法（兜底，部分系统有效）。"""
    try:
        sid = _KERNEL32.WTSGetActiveConsoleSessionId()
        ptr = ctypes.c_void_p()
        nbytes = wintypes.DWORD()
        ok = _WTSAPI.WTSQuerySessionInformationW(
            0, sid, WTSSessionInfoEx, ctypes.byref(ptr), ctypes.byref(nbytes)
        )
        if not ok or not ptr.value:
            return None
        try:
            info = ctypes.cast(ptr, ctypes.POINTER(WTS_SESSIONINFOEXW)).contents
            return bool(info.SessionFlags & WTS_SESSIONSTATE_LOCK)
        finally:
            _WTSAPI.WTSFreeMemory(ptr)
    except Exception:
        return None


def session_locked():
    """查询当前会话是否处于锁屏状态。

    True=已锁定, False=未锁定, None=查询失败（按未锁定处理，避免死循环）。
    """
    result = _locked_by_desktop()
    if result is not None:
        return result
    return _locked_by_flags()


class SessionMonitor:
    """轮询锁屏/解锁状态，状态变化时在工作线程中触发回调。"""

    def __init__(self, on_lock=None, on_unlock=None, poll_interval: float = 1.0):
        self.on_lock = on_lock or (lambda: None)
        self.on_unlock = on_unlock or (lambda: None)
        self.poll_interval = poll_interval
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._poll_loop, name="session-monitor", daemon=True
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _poll_loop(self) -> None:
        prev = session_locked()
        while not self._stop.is_set():
            time.sleep(self.poll_interval)
            cur = session_locked()
            if cur is None:
                continue  # 查询失败则跳过本次
            if cur and not prev:
                log("检测到锁屏")
                threading.Thread(target=self.on_lock, daemon=True).start()
            elif not cur and prev:
                log("检测到解锁")
                threading.Thread(target=self.on_unlock, daemon=True).start()
            prev = cur
