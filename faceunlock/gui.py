"""主界面（tkinter）+ 系统托盘。"""
from __future__ import annotations

import ctypes
import time
import tkinter as tk
from tkinter import messagebox

from . import startup
from .config import APP_NAME, SAMPLE_PHOTO, load_profile, save_profile
from .tray import Tray


class EnrollDialog:
    """人脸录入对话框：实时预览 + 自动采集多张样本。"""

    def __init__(self, parent, profile: dict):
        self.profile = profile
        self.result = False
        self.encodings = []
        self._cap = None
        self._previewing = False
        self._collecting = False
        self._deadline = 0.0
        self._target = 5

        self.top = tk.Toplevel(parent)
        self.top.title("录入人脸")
        self.top.geometry("360x360")
        self.top.resizable(False, False)
        self.top.protocol("WM_DELETE_WINDOW", self.cancel)

        self.preview_var = tk.StringVar(value="正在打开摄像头…")
        self.preview = tk.Label(
            self.top, textvariable=self.preview_var, width=45, height=13,
            relief="solid", bg="black",
        )
        self.preview.pack(padx=10, pady=(10, 4))

        self.info_var = tk.StringVar(value="请正对摄像头，然后点击“开始录入”")
        tk.Label(self.top, textvariable=self.info_var, wraplength=340).pack(pady=2)

        btns = tk.Frame(self.top)
        btns.pack(pady=6)
        self.start_btn = tk.Button(btns, text="开始录入", command=self.begin)
        self.start_btn.pack(side="left", padx=6)
        tk.Button(btns, text="取消", command=self.cancel).pack(side="left", padx=6)

        self._open_camera()

    # ---------------- 摄像头 ----------------

    def _open_camera(self) -> None:
        from . import camera
        self._cap = camera.open_camera(int(self.profile.get("camera_index", 0)))
        if self._cap is None:
            self.info_var.set("❌ 无法打开摄像头！\n请检查摄像头驱动与 Windows 隐私设置中的相机权限。")
            self.start_btn.config(state="disabled")
            return
        self._previewing = True
        self._pump_preview()

    def _pump_preview(self) -> None:
        if not self._previewing:
            return
        try:
            from . import camera
            frame = camera.grab_frame(self._cap)
            if frame is not None:
                import cv2
                from PIL import Image, ImageTk
                small = cv2.resize(frame, (300, 210))
                rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
                photo = ImageTk.PhotoImage(Image.fromarray(rgb))
                self.preview.configure(image=photo)
                self.preview.image = photo
                self.preview_var.set("")
            else:
                self.preview_var.set("正在获取画面…")
            if self._collecting:
                self._collect_step()
            self.top.after(66, self._pump_preview)
        except Exception:
            self._previewing = False

    # ---------------- 采集 ----------------

    def begin(self) -> None:
        self._collecting = True
        self._deadline = time.time() + 10.0
        self.encodings = []
        self.start_btn.config(state="disabled")

    def _collect_step(self) -> None:
        from . import camera, face
        if len(self.encodings) >= self._target or time.time() > self._deadline:
            self._finish()
            return
        frame = camera.grab_frame(self._cap)
        if frame is not None:
            try:
                encs = face.encode_faces(frame)
            except Exception:
                encs = []
            if encs:
                self.encodings.append(encs[0])
        self.info_var.set(f"已采集 {len(self.encodings)}/{self._target} 张，请保持正对摄像头")

    def _finish(self) -> None:
        self._collecting = False
        if self.encodings:
            try:
                from . import camera
                import cv2
                frame = camera.grab_frame(self._cap)
                if frame is not None:
                    from .config import APP_DIR
                    APP_DIR.mkdir(parents=True, exist_ok=True)
                    cv2.imwrite(str(SAMPLE_PHOTO), frame)
            except Exception:
                pass
            self.result = True
            self._close()
        else:
            self.info_var.set("❌ 未检测到人脸，请调整光线与角度后重试")
            self.start_btn.config(state="normal")

    def cancel(self) -> None:
        self._close()

    def _close(self) -> None:
        self._previewing = False
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
        try:
            self.top.destroy()
        except Exception:
            pass


class CredentialDialog:
    """解锁凭据设置对话框（掩码输入）。"""

    def __init__(self, parent):
        self.ok = False
        self.value = ""

        self.top = tk.Toplevel(parent)
        self.top.title("设置解锁凭据")
        self.top.geometry("420x220")
        self.top.resizable(False, False)
        self.top.transient(parent)
        self.top.grab_set()

        hint = ("请输入锁屏界面需要输入的凭据（Windows 账户密码或 PIN）。\n"
                "请确保锁屏界面默认的登录方式与录入的凭据一致。\n"
                "凭据将使用 Windows DPAPI 加密保存到本机（仅当前用户可解密）。")
        tk.Label(self.top, text=hint, justify="left", wraplength=400).pack(padx=14, pady=(12, 8))

        row1 = tk.Frame(self.top)
        row1.pack(pady=4)
        tk.Label(row1, text="凭据：").pack(side="left")
        self.entry = tk.Entry(row1, show="*", width=28)
        self.entry.pack(side="left")

        row2 = tk.Frame(self.top)
        row2.pack(pady=4)
        tk.Label(row2, text="确认：").pack(side="left")
        self.entry2 = tk.Entry(row2, show="*", width=28)
        self.entry2.pack(side="left")

        btns = tk.Frame(self.top)
        btns.pack(pady=10)
        tk.Button(btns, text="确定", command=self._ok).pack(side="left", padx=8)
        tk.Button(btns, text="取消", command=self.top.destroy).pack(side="left", padx=8)

        self.top.bind("<Return>", lambda _e: self._ok())

    def _ok(self) -> None:
        v1 = self.entry.get()
        v2 = self.entry2.get()
        if not v1:
            messagebox.showwarning(APP_NAME, "凭据不能为空", parent=self.top)
            return
        if v1 != v2:
            messagebox.showwarning(APP_NAME, "两次输入不一致", parent=self.top)
            return
        self.value = v1
        self.ok = True
        self.top.destroy()


class App:
    """主程序：GUI + 托盘 + 锁屏监听。"""

    def __init__(self, start_hidden: bool = False):
        self.profile = load_profile()
        self.agent = None
        self.monitor = None
        self.tray = None
        self._build_ui()
        self._refresh()
        if start_hidden:
            self.root.withdraw()

    # ---------------- 界面 ----------------

    def _build_ui(self) -> None:
        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} - 人脸识别自动解锁")
        self.root.geometry("480x330")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._hide)

        self.status_var = tk.StringVar()
        tk.Label(
            self.root, textvariable=self.status_var, justify="left", anchor="w",
            wraplength=450, font=("Microsoft YaHei UI", 10),
        ).pack(fill="x", padx=14, pady=(14, 4))

        btns = tk.Frame(self.root)
        btns.pack(fill="x", padx=14)
        self._add_button(btns, "开启自动解锁（含开机自启）", self.enable)
        self._add_button(btns, "关闭自动解锁（移除开机自启）", self.disable)
        self._add_button(btns, "录入人脸…", self.enroll)
        self._add_button(btns, "设置解锁凭据…", self.credential)
        self._add_button(btns, "锁屏自测（立即锁定并识脸解锁）", self.selftest)
        self._add_button(btns, "退出（完全退出程序）", self.exit_app)

        tk.Label(
            self.root,
            text="提示：点击窗口关闭按钮只会隐藏到托盘，程序继续运行。",
            fg="gray", font=("Microsoft YaHei UI", 9),
        ).pack(pady=(6, 8))

    def _add_button(self, parent, text, command) -> None:
        tk.Button(parent, text=text, command=command, pady=2).pack(fill="x", pady=3)

    def _refresh(self) -> None:
        self.profile = load_profile()
        enabled = self.profile.get("enabled")
        auto = startup.autostart_enabled()
        enrolled = self.profile.get("enrolled")
        cred = self.profile.get("has_credential")
        lines = [
            f"自动解锁状态：{'✔ 已开启' if enabled else '✘ 已关闭'}",
            f"开机自启：{'✔ 已设置（重启后自动运行）' if auto else '✘ 未设置'}",
            f"已录入人脸：{'✔ 是' if enrolled else '✘ 否'}",
            f"已设置解锁凭据：{'✔ 是' if cred else '✘ 否'}",
            "",
            "关闭自动解锁后，即使重启电脑也不会自动开启。",
        ]
        self.status_var.set("\n".join(lines))
        if self.tray is not None:
            self.tray.update()

    # ---------------- 操作 ----------------

    def enable(self) -> None:
        self.profile["enabled"] = True
        save_profile(self.profile)
        startup.enable_autostart()
        self._refresh()
        messagebox.showinfo(APP_NAME, "已开启自动解锁并设置开机自启。\n现在锁定电脑即可通过人脸解锁。")

    def disable(self) -> None:
        self.profile["enabled"] = False
        save_profile(self.profile)
        startup.disable_autostart()
        self._refresh()
        messagebox.showinfo(APP_NAME, "已关闭自动解锁，并移除开机自启。\n重启电脑后不会自动开启。")

    def enroll(self) -> None:
        if not self.profile.get("enabled"):
            messagebox.showinfo(APP_NAME, "当前处于关闭状态。\n建议先开启自动解锁，再录入人脸。")
        dlg = EnrollDialog(self.root, self.profile)
        self.root.wait_window(dlg.top)
        if dlg.result and dlg.encodings:
            self.profile["encodings"] = dlg.encodings
            self.profile["enrolled"] = True
            save_profile(self.profile)
            self._refresh()
            messagebox.showinfo(APP_NAME, f"人脸录入成功（{len(dlg.encodings)} 张样本）。")

    def credential(self) -> None:
        dlg = CredentialDialog(self.root)
        self.root.wait_window(dlg.top)
        if dlg.ok:
            try:
                from .secure_store import encrypt
                blob = encrypt(dlg.value)
            except Exception as exc:
                messagebox.showerror(APP_NAME, f"凭据加密失败：{exc}")
                return
            self.profile["credential"] = blob
            self.profile["has_credential"] = True
            save_profile(self.profile)
            self._refresh()
            messagebox.showinfo(APP_NAME, "解锁凭据已保存（Windows DPAPI 加密，仅当前用户可解密）。")

    def selftest(self) -> None:
        if not self.profile.get("enrolled") or not self.profile.get("has_credential"):
            messagebox.showwarning(APP_NAME, "请先录入人脸并设置解锁凭据。")
            return
        if not self.profile.get("enabled"):
            messagebox.showwarning(APP_NAME, "自动解锁当前处于关闭状态，请先开启。")
            return
        ok = messagebox.askyesno(
            APP_NAME,
            "即将锁定电脑，程序会自动识脸并尝试解锁。\n请保持正对摄像头。\n\n继续？",
        )
        if not ok:
            return
        from .config import log
        log("锁屏自测：即将锁定")
        if self.tray is not None:
            self.tray.notify("即将锁定电脑，随后自动识脸解锁…")
        self._hide()
        self.root.after(300, self._lock_workstation)

    def _lock_workstation(self) -> None:
        from .config import log
        try:
            ctypes.windll.user32.LockWorkStation()
            log("锁屏自测：已调用 LockWorkStation")
        except Exception as exc:
            log(f"锁屏自测：锁定失败 {exc}")

    # ---------------- 生命周期 ----------------

    def _hide(self) -> None:
        self.root.withdraw()

    def show(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def exit_app(self) -> None:
        if self.monitor is not None:
            self.monitor.stop()
        if self.tray is not None:
            self.tray.stop()
        try:
            self.root.destroy()
        except Exception:
            pass

    def start(self) -> None:
        """启动监听与托盘，进入主循环。"""
        from .session import SessionMonitor
        from .unlock_agent import UnlockAgent

        tray_callbacks = {
            "get_state": lambda: {"enabled": bool(self.profile.get("enabled"))},
            "enable": lambda: self.root.after(0, self.enable),
            "disable": lambda: self.root.after(0, self.disable),
            "enroll": lambda: self.root.after(0, self.enroll),
            "credential": lambda: self.root.after(0, self.credential),
            "selftest": lambda: self.root.after(0, self.selftest),
            "show": lambda: self.root.after(0, self.show),
            "exit": lambda: self.root.after(0, self.exit_app),
        }
        self.tray = Tray(tray_callbacks)
        self.tray.start()

        self.agent = UnlockAgent(self.profile, notify=self.tray.notify)
        self.monitor = SessionMonitor(
            on_lock=self.agent.on_lock, on_unlock=self.agent.on_unlock
        )
        self.monitor.start()
        if self.profile.get("enabled") and self.profile.get("check_on_startup", True):
            self.agent.check_on_startup()

        self._refresh()
        self.root.mainloop()
