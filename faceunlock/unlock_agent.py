"""核心流程：锁屏事件 → 摄像头识脸 → 注入凭据 → 验证解锁。"""
from __future__ import annotations

import threading
import time

from . import camera, input_inject, session
from .config import log


class UnlockAgent:
    """锁屏时自动识脸解锁。notify(msg) 用于托盘气泡提示。"""

    def __init__(self, profile: dict, notify=None):
        self.profile = profile
        self.notify = notify or (lambda msg: None)
        self._worker = None
        self._guard = threading.Lock()

    # ---------------- 事件入口 ----------------

    def on_lock(self) -> None:
        if not self.profile.get("enabled"):
            log("锁屏事件触发，但自动解锁处于关闭状态")
            return
        with self._guard:
            if self._worker and self._worker.is_alive():
                log("锁屏事件触发，已有解锁尝试在进行，忽略")
                return
            log("锁屏事件触发，开始识脸解锁")
            self._worker = threading.Thread(
                target=self._loop, name="unlock-worker", daemon=True
            )
            self._worker.start()

    def on_unlock(self) -> None:
        pass

    def check_on_startup(self) -> None:
        """启动时若已处于锁屏（如开机自动登录后被立即锁定），立即尝试解锁。"""
        if not self.profile.get("enabled"):
            return

        def _delayed() -> None:
            time.sleep(2.0)
            if session.session_locked():
                log("启动时发现已处于锁屏，开始尝试解锁")
                self.on_lock()

        threading.Thread(target=_delayed, name="startup-check", daemon=True).start()

    # ---------------- 解锁循环 ----------------

    def _loop(self) -> None:
        p = self.profile
        if not p.get("enrolled") or not p.get("has_credential"):
            log("已锁屏，但尚未录入人脸或设置凭据，跳过")
            return
        try:
            from .secure_store import decrypt
            credential = decrypt(p["credential"])
        except Exception as exc:
            log(f"凭据解密失败: {exc}")
            return

        time.sleep(2.0)  # 等待锁屏界面稳定
        attempts = 0
        # 仅在确认已解锁时退出；查询失败(None)时保守地继续尝试
        while session.session_locked() is not False:
            attempts += 1
            log(f"第 {attempts} 次尝试解锁")
            if self._try_once(credential):
                return
            if attempts < int(p.get("fast_attempts", 6)):
                time.sleep(float(p.get("fast_interval", 4.0)))
            else:
                time.sleep(float(p.get("slow_interval", 60.0)))

    def _type_credential(self, credential: str) -> bool:
        """输入凭据：优先 Interception 内核注入（可到达锁屏），否则 SendInput。

        重试最多 3 次（注入偶发失败时）。
        """
        from . import interception_inject
        p = self.profile
        char_delay = float(p.get("char_delay", 0.02))
        if interception_inject.driver_available():
            log("使用 Interception 内核注入")
            backend = interception_inject.type_credential
        else:
            log("Interception 驱动不可用，退回 SendInput")
            backend = lambda cred: input_inject.type_credential(
                cred,
                mode=str(p.get("type_mode", "unicode")),
                char_delay=char_delay,
            )
        for attempt in range(3):
            if backend(credential):
                return True
            log(f"注入第 {attempt + 1} 次失败，重试")
            time.sleep(1.0)
        return False

    def _try_once(self, credential: str) -> bool:
        p = self.profile
        if not p.get("encodings"):
            log("未录入人脸样本")
            return False
        try:
            cap = camera.open_camera(int(p.get("camera_index", 0)))
            if cap is None:
                log("无法打开摄像头")
                return False
            try:
                from . import face
                matched = 0
                seen_faces = 0
                frames = max(1, int(p.get("max_frames_per_try", 8)))
                for _ in range(frames):
                    frame = camera.grab_frame(cap)
                    if frame is None:
                        continue
                    encodings = face.encode_faces(frame)
                    if not encodings:
                        matched = 0
                        continue
                    seen_faces += 1
                    best = min(
                        d for d in (face.best_distance(e, p["encodings"]) for e in encodings)
                        if d is not None
                    ) if encodings else None
                    if best is not None and best <= float(p.get("tolerance", 0.5)):
                        matched += 1
                        log(f"帧命中（距离 {best:.3f}，{matched}/{p.get('min_frames', 2)}）")
                        if matched >= int(p.get("min_frames", 2)):
                            break
                    else:
                        log(f"帧未命中（距离 {best}）")
                        matched = 0
            finally:
                cap.release()

            if matched < int(p.get("min_frames", 2)):
                log(f"本次尝试未通过（检出人脸 {seen_faces} 帧）")
                return False

            log("人脸匹配成功，正在输入解锁凭据")
            if not self._type_credential(credential):
                log("按键注入失败")
                return False

            # 验证是否已解锁
            for _ in range(25):
                time.sleep(0.4)
                state = session.session_locked()
                if state is False:
                    log("解锁成功")
                    self.notify("✅ 已通过人脸识别解锁电脑")
                    return True
                if state is None:
                    break
            log("已输入凭据但仍在锁屏，稍后重试")
            return False
        except Exception as exc:
            log(f"尝试解锁出错: {exc}")
            return False
