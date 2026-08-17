"""Interception 内核级键盘注入（可到达锁屏安全桌面）。

SendInput 受 UIPI 限制无法向锁屏注入按键（本机已实测，普通与管理员权限均无效）；
Interception 是内核过滤驱动，在驱动层注入，可到达任意桌面（含 Winlogon 安全桌面）。

依赖：
  1. lib/interception/Interception/library/x64/interception.dll（已随项目提供）
  2. 已安装 Interception 驱动（lib/interception/.../install-interception.exe 管理员安装一次）

注意：Interception 只能发送扫描码，无法输入中文等无扫描码映射的字符。
"""
from __future__ import annotations

import ctypes
import os
import sys
import time
from ctypes import wintypes

from .config import log

INTERCEPTION_KEYBOARD = 1  # INTERCEPTION_KEYBOARD(0) = 1

INTERCEPTION_KEY_DOWN = 0x00
INTERCEPTION_KEY_UP = 0x01

SC_LSHIFT = 0x2A
SC_ENTER = 0x1C

_PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DLL = None
_LOADED = False


class InterceptionKeyStroke(ctypes.Structure):
    _fields_ = [
        ("code", ctypes.c_ushort),
        ("state", ctypes.c_ushort),
        ("information", ctypes.c_uint),
    ]


def _find_dll() -> str:
    candidates = [
        os.path.join(_PROJECT_DIR, "lib", "interception", "Interception", "library", "x64", "interception.dll"),
        os.path.join(_PROJECT_DIR, "lib", "interception", "x64", "interception.dll"),
        os.path.join(os.path.dirname(sys.executable), "interception.dll"),
        os.path.join(os.path.dirname(sys.executable), "Library", "bin", "interception.dll"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return ""


def _load() -> bool:
    global _DLL, _LOADED
    if _LOADED:
        return _DLL is not None
    _LOADED = True
    dll_path = _find_dll()
    if not dll_path:
        log("未找到 interception.dll")
        return False
    try:
        dll = ctypes.CDLL(dll_path)
        dll.interception_create_context.restype = ctypes.c_void_p
        dll.interception_create_context.argtypes = []
        dll.interception_destroy_context.argtypes = [ctypes.c_void_p]
        dll.interception_send.restype = ctypes.c_int
        dll.interception_send.argtypes = [
            ctypes.c_void_p, ctypes.c_int,
            ctypes.POINTER(InterceptionKeyStroke), ctypes.c_uint,
        ]
        _DLL = dll
        return True
    except Exception as exc:
        log(f"加载 interception.dll 失败: {exc}")
        return False


def driver_available() -> bool:
    """驱动是否已安装（create_context 返回非空）。"""
    if not _load():
        return False
    try:
        ctx = _DLL.interception_create_context()
        if ctx:
            _DLL.interception_destroy_context(ctx)
            return True
        return False
    except Exception:
        return False


def _send_stroke(ctx, code: int, state: int) -> bool:
    stroke = InterceptionKeyStroke(code, state, 0)
    n = _DLL.interception_send(ctx, INTERCEPTION_KEYBOARD, ctypes.byref(stroke), 1)
    return n == 1


def _char_events(ch: str):
    """字符 -> [(scancode, state), ...]；无扫描码映射返回 None。"""
    vk = ctypes.windll.user32.VkKeyScanW(ord(ch)) & 0xFFFF
    base_vk = vk & 0xFF
    if base_vk == 0xFF:
        return None
    scan = ctypes.windll.user32.MapVirtualKeyW(base_vk, 0)
    if not scan:
        return None
    if (vk >> 8) & 1:  # 需要 Shift
        return [
            (SC_LSHIFT, INTERCEPTION_KEY_DOWN),
            (scan, INTERCEPTION_KEY_DOWN),
            (scan, INTERCEPTION_KEY_UP),
            (SC_LSHIFT, INTERCEPTION_KEY_UP),
        ]
    return [
        (scan, INTERCEPTION_KEY_DOWN),
        (scan, INTERCEPTION_KEY_UP),
    ]


def type_credential(credential: str, char_delay: float = 0.02) -> bool:
    """通过 Interception 注入凭据并回车。返回是否全部发送成功。"""
    if not credential or not _load():
        return False
    ctx = _DLL.interception_create_context()
    if not ctx:
        log("Interception 驱动不可用（可能未安装）")
        return False
    try:
        # 唤醒屏幕（显示器可能已关闭）
        _send_stroke(ctx, SC_LSHIFT, INTERCEPTION_KEY_DOWN)
        _send_stroke(ctx, SC_LSHIFT, INTERCEPTION_KEY_UP)
        time.sleep(0.4)
        for ch in credential:
            events = _char_events(ch)
            if events is None:
                log(f"字符 {ch!r} 无扫描码映射，无法注入")
                return False
            for scan, state in events:
                if not _send_stroke(ctx, scan, state):
                    log(f"发送失败 scan={scan:#x}")
                    return False
                time.sleep(0.005)
            if char_delay > 0:
                time.sleep(char_delay)
        ok = _send_stroke(ctx, SC_ENTER, INTERCEPTION_KEY_DOWN) and _send_stroke(
            ctx, SC_ENTER, INTERCEPTION_KEY_UP
        )
        return ok
    finally:
        _DLL.interception_destroy_context(ctx)
