"""依赖检查。"""
from __future__ import annotations

import importlib

REQUIRED = {
    "cv2": "opencv-python",
    "face_recognition": "face-recognition",
    "PIL": "pillow",
    "pystray": "pystray",
}


def missing() -> list:
    out = []
    for module, pkg in REQUIRED.items():
        try:
            importlib.import_module(module)
        except Exception:
            out.append((module, pkg))
    return out
