"""系统托盘图标（pystray）。"""
from __future__ import annotations

import threading

import pystray
from PIL import Image, ImageDraw


def _make_icon() -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((4, 4, 60, 60), fill=(52, 120, 246, 255))
    draw.ellipse((18, 22, 28, 32), fill=(255, 255, 255, 255))
    draw.ellipse((36, 22, 46, 32), fill=(255, 255, 255, 255))
    draw.arc((18, 34, 46, 52), start=20, end=160, fill=(255, 255, 255, 255), width=4)
    return img


class Tray:
    """callbacks: {"get_state", "enable", "disable", "enroll",
    "credential", "selftest", "show", "exit"}（均为可调用对象）。"""

    def __init__(self, callbacks: dict):
        self._callbacks = callbacks
        self._icon = None

    def _safe(self, fn) -> None:
        try:
            fn()
        except Exception:
            pass

    def _build_menu(self) -> pystray.Menu:
        enabled = bool(self._callbacks["get_state"]().get("enabled"))
        items = [
            pystray.MenuItem(
                "人脸识别自动解锁（已开启）" if enabled else "人脸识别自动解锁（已关闭）",
                None, enabled=False,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("开启自动解锁（含开机自启）", lambda: self._safe(self._callbacks["enable"])),
            pystray.MenuItem("关闭自动解锁（移除开机自启）", lambda: self._safe(self._callbacks["disable"])),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("录入人脸…", lambda: self._safe(self._callbacks["enroll"])),
            pystray.MenuItem("设置解锁凭据…", lambda: self._safe(self._callbacks["credential"])),
            pystray.MenuItem("锁屏自测", lambda: self._safe(self._callbacks["selftest"])),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("显示主界面", lambda: self._safe(self._callbacks["show"])),
            pystray.MenuItem("退出", lambda: self._safe(self._callbacks["exit"])),
        ]
        return pystray.Menu(*items)

    def start(self) -> None:
        self._icon = pystray.Icon("FaceUnlock", _make_icon(), "人脸识别自动解锁", self._build_menu())
        threading.Thread(target=self._icon.run, daemon=True).start()

    def update(self) -> None:
        if self._icon is not None:
            try:
                self._icon.menu = self._build_menu()
            except Exception:
                pass

    def notify(self, message: str, title: str = "人脸识别自动解锁") -> None:
        if self._icon is not None:
            try:
                self._icon.notify(message, title)
            except Exception:
                pass

    def stop(self) -> None:
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
