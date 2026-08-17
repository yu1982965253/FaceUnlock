"""使用 Windows DPAPI 加解密解锁凭据（仅当前 Windows 用户可解密）。"""
from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes

CRYPTPROTECT_UI_FORBIDDEN = 0x1

_CRYPT32 = ctypes.windll.crypt32
_KERNEL32 = ctypes.windll.kernel32


class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _setup() -> None:
    _CRYPT32.CryptProtectData.argtypes = [
        ctypes.POINTER(DATA_BLOB), wintypes.LPCWSTR,
        ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p,
        wintypes.DWORD, ctypes.POINTER(DATA_BLOB),
    ]
    _CRYPT32.CryptProtectData.restype = wintypes.BOOL
    _CRYPT32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(DATA_BLOB), ctypes.POINTER(wintypes.LPCWSTR),
        ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p,
        wintypes.DWORD, ctypes.POINTER(DATA_BLOB),
    ]
    _CRYPT32.CryptUnprotectData.restype = wintypes.BOOL
    _KERNEL32.LocalFree.argtypes = [wintypes.HLOCAL]


def _make_blob(data: bytes) -> DATA_BLOB:
    buf = ctypes.create_string_buffer(data, len(data))
    return DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def _read_blob(blob: DATA_BLOB) -> bytes:
    return ctypes.string_at(blob.pbData, blob.cbData)


def _free(blob: DATA_BLOB) -> None:
    if blob.pbData:
        _KERNEL32.LocalFree(blob.pbData)


def encrypt(plain: str) -> str:
    """加密为 base64 字符串。"""
    _setup()
    data_in = _make_blob(plain.encode("utf-16-le"))
    data_out = DATA_BLOB()
    ok = _CRYPT32.CryptProtectData(
        ctypes.byref(data_in), None, None, None, None,
        CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(data_out),
    )
    if not ok:
        raise ctypes.WinError()
    try:
        return base64.b64encode(_read_blob(data_out)).decode("ascii")
    finally:
        _free(data_out)


def decrypt(b64: str) -> str:
    """解密 base64 字符串。"""
    _setup()
    data_in = _make_blob(base64.b64decode(b64))
    data_out = DATA_BLOB()
    ok = _CRYPT32.CryptUnprotectData(
        ctypes.byref(data_in), None, None, None, None, 0, ctypes.byref(data_out),
    )
    if not ok:
        raise ctypes.WinError()
    try:
        return _read_blob(data_out).decode("utf-16-le")
    finally:
        _free(data_out)
