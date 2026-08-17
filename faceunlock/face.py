"""人脸检测与编码（face_recognition / dlib）。"""
from __future__ import annotations

import cv2
import face_recognition


def encode_faces(frame):
    """检测帧中所有人脸，返回编码列表 [np.ndarray, ...]。"""
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    locations = face_recognition.face_locations(rgb)
    if not locations:
        return []
    return list(face_recognition.face_encodings(rgb, locations))


def best_distance(encoding, known_encodings):
    """未知编码与已知集合的最小欧氏距离；无已知样本返回 None。"""
    if not known_encodings:
        return None
    distances = face_recognition.face_distance(known_encodings, encoding)
    return float(min(distances))
