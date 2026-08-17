"""向锁屏界面注入键盘输入（SendInput）。

关键点：锁屏界面接受 SendInput 的字符输入，但 Enter 键必须以
“扫描码”方式发送（虚拟键码 VK_RETURN 在锁屏上无效）。
"""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

_USER32 = ctypes.windll.user32

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008

VK_LSHIFT = 0xA0
SC_SHIFT = 0x2A
SC_ENTER = 0x1C

_USER32.VkKeyScanW.argtypes = [wintypes.WORD]
_USER32.VkKeyScanW.restype = ctypes.c_short
_USER32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
_USER32.MapVirtualKeyW.restype = wintypes.UINT


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),  # ULONG_PTR
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_UNION)]


# 64 位 Windows 上 INPUT 结构必须为 40 字节，否则 SendInput 注入失败
assert ctypes.sizeof(INPUT) == 40, f"INPUT 结构大小异常: {ctypes.sizeof(INPUT)}"


def _send(events) -> int:
    """发送一组键盘事件，返回成功注入的事件数。"""
    n = len(events)
    if n == 0:
        return 0
    arr = (INPUT * n)()
    for i, ki in enumerate(events):
        arr[i].type = INPUT_KEYBOARD
        arr[i].ki = ki
    _USER32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    _USER32.SendInput.restype = wintypes.UINT
    return int(_USER32.SendInput(n, arr, ctypes.sizeof(INPUT)))


def _key(vk: int = 0, scan: int = 0, flags: int = 0) -> KEYBDINPUT:
    return KEYBDINPUT(vk, scan, flags, 0, 0)


def _char_events(ch: str, mode: str):
    """单个字符的按键事件序列。"""
    code = ord(ch)
    if mode == "scancode":
        vk = _USER32.VkKeyScanW(code) & 0xFFFF
        base_vk = vk & 0xFF
        if base_vk != 0xFF:
            scan = _USER32.MapVirtualKeyW(base_vk, 0)
            if scan:
                if (vk >> 8) & 1:  # 需要 Shift
                    return [
                        _key(VK_LSHIFT, SC_SHIFT, KEYEVENTF_SCANCODE),
                        _key(0, scan, KEYEVENTF_SCANCODE),
                        _key(0, scan, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP),
                        _key(VK_LSHIFT, SC_SHIFT, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP),
                    ]
                return [
                    _key(0, scan, KEYEVENTF_SCANCODE),
                    _key(0, scan, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP),
                ]
    # 默认 unicode 模式（不受键盘布局/大写影响）
    return [
        _key(0, code, KEYEVENTF_UNICODE),
        _key(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP),
    ]


def type_credential(credential: str, mode: str = "unicode", char_delay: float = 0.02) -> bool:
    """先唤醒屏幕（若显示器已关闭），再输入凭据并回车。

    返回是否全部注入成功（不代表解锁成功，需另行验证会话状态）。
    """
    if not credential:
        return False
    # 显示器可能已关闭：先轻按一次 Shift 唤醒
    _send([
        _key(VK_LSHIFT, SC_SHIFT, KEYEVENTF_SCANCODE),
        _key(VK_LSHIFT, SC_SHIFT, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP),
    ])
    time.sleep(0.4)
    for ch in credential:
        events = _char_events(ch, mode)
        if _send(events) != len(events):
            return False
        if char_delay > 0:
            time.sleep(char_delay)
    enter = [
        _key(0, SC_ENTER, KEYEVENTF_SCANCODE),
        _key(0, SC_ENTER, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP),
    ]
    return _send(enter) == 2
