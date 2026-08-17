"""配置与数据存储：%APPDATA%\\FaceUnlock"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

APP_NAME = "FaceUnlock"
APP_DIR = Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME
PROFILE_FILE = APP_DIR / "profile.json"
LOG_FILE = APP_DIR / "face_unlock.log"
SAMPLE_PHOTO = APP_DIR / "enrolled_sample.jpg"

DEFAULT_PROFILE = {
    "enabled": False,            # 自动解锁总开关（关闭后不监听、不启动，重启也不恢复）
    "has_credential": False,     # 是否已保存解锁凭据
    "credential": None,          # DPAPI 加密后的凭据（base64）
    "encodings": [],             # 已录入的人脸 128 维编码列表
    "enrolled": False,           # 是否已录入人脸
    "tolerance": 0.5,            # 人脸比对阈值（越小越严格）
    "camera_index": 0,           # 摄像头索引
    "type_mode": "unicode",      # 输入模式: unicode（默认） | scancode
    "char_delay": 0.02,          # 每字符间隔秒数
    "fast_attempts": 6,          # 快速尝试次数
    "fast_interval": 4.0,        # 快速尝试间隔秒数
    "slow_interval": 60.0,       # 慢速重试间隔秒数（之后持续低频尝试）
    "max_frames_per_try": 8,     # 每次尝试最多检测帧数
    "min_frames": 2,             # 连续命中次数（防误识别）
    "check_on_startup": True,    # 启动时若已处于锁屏则立即尝试解锁
}


def load_profile() -> dict:
    data = dict(DEFAULT_PROFILE)
    try:
        if PROFILE_FILE.exists():
            saved = json.loads(PROFILE_FILE.read_text("utf-8"))
            if isinstance(saved, dict):
                data.update(saved)
    except Exception:
        pass
    return data


def save_profile(profile: dict) -> None:
    data = dict(profile)
    if "encodings" in data:
        data["encodings"] = [
            e.tolist() if hasattr(e, "tolist") else list(e)
            for e in data["encodings"]
        ]
    APP_DIR.mkdir(parents=True, exist_ok=True)
    PROFILE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")


def log(msg: str) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except Exception:
        pass
