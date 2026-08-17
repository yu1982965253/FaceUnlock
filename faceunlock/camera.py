"""摄像头采集封装（OpenCV）。"""
from __future__ import annotations

import cv2

_BACKENDS = (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY)


def open_camera(index: int = 0):
    """按优先级尝试各后端打开摄像头，失败返回 None。"""
    for backend in _BACKENDS:
        try:
            cap = cv2.VideoCapture(index, backend)
        except Exception:
            continue
        if cap.isOpened():
            return cap
        cap.release()
    return None


def grab_frame(cap):
    """读取一帧，失败返回 None。"""
    try:
        ok, frame = cap.read()
    except Exception:
        return None
    if not ok or frame is None:
        return None
    return frame
