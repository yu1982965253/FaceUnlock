@echo off
rem 启动人脸识别自动解锁（无控制台窗口，常驻托盘）
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
    echo 请先运行 install_deps.bat 安装环境。
    pause
    exit /b 1
)
start "" .venv\Scripts\pythonw.exe run_face_unlock.py %*
