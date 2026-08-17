"""人脸识别自动解锁电脑 —— 程序入口。

用法：
  pythonw run_face_unlock.py            启动主界面
  pythonw run_face_unlock.py --autostart  开机自启模式（隐藏到托盘）
  python  run_face_unlock.py --enable     开启自动解锁（含开机自启）
  python  run_face_unlock.py --disable    关闭自动解锁（移除开机自启）
  python  run_face_unlock.py --status     查看状态
"""
from __future__ import annotations

import argparse
import ctypes
import sys


def _already_running() -> bool:
    """单实例保护：防止同时运行两份导致重复注入按键。"""
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.CreateMutexW(None, False, "Local\\FaceUnlockSingleton")
        err = ctypes.get_last_error()
        if handle and err == 0:  # 首次创建
            return False
        return True  # ERROR_ALREADY_EXISTS = 183
    except Exception:
        return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="人脸识别自动解锁电脑")
    parser.add_argument("--autostart", action="store_true", help="开机自启模式（隐藏主界面）")
    parser.add_argument("--enable", action="store_true", help="开启自动解锁并设置开机自启")
    parser.add_argument("--disable", action="store_true", help="关闭自动解锁并移除开机自启")
    parser.add_argument("--status", action="store_true", help="打印当前状态后退出")
    args = parser.parse_args(argv)

    from faceunlock.config import load_profile, log, save_profile

    profile = load_profile()

    if args.status:
        from faceunlock import startup
        print(f"自动解锁：{'开启' if profile.get('enabled') else '关闭'}")
        print(f"开机自启：{'已设置' if startup.autostart_enabled() else '未设置'}")
        print(f"已录入人脸：{'是' if profile.get('enrolled') else '否'}")
        print(f"已设置凭据：{'是' if profile.get('has_credential') else '否'}")
        return 0

    if args.enable:
        from faceunlock import startup
        profile["enabled"] = True
        save_profile(profile)
        startup.enable_autostart()
        log("已通过命令行开启自动解锁")
    elif args.disable:
        from faceunlock import startup
        profile["enabled"] = False
        save_profile(profile)
        startup.disable_autostart()
        log("已通过命令行关闭自动解锁")

    if _already_running():
        print("程序已在运行中。")
        return 1

    from faceunlock.deps import missing
    miss = missing()
    if miss:
        names = ", ".join(pkg for _, pkg in miss)
        msg = (
            f"缺少依赖：{names}\n\n"
            f"请先安装依赖：\n"
            f"  cd 项目目录\n"
            f"  .venv\\Scripts\\pip install -r requirements.txt\n"
            f"或直接运行 install_deps.bat"
        )
        print(msg)
        try:
            from tkinter import messagebox
            messagebox.showerror("人脸识别自动解锁 - 依赖缺失", msg)
        except Exception:
            pass
        return 2

    log("程序启动")
    from faceunlock.gui import App
    app = App(start_hidden=args.autostart)
    app.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
