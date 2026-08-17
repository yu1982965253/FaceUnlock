@echo off
rem 安装依赖（首次使用前运行一次；全程走清华镜像 + conda-forge 预编译 dlib，很快）
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo 未找到 Python，请先安装 Python 3.10 - 3.12（勾选 Add to PATH）后重试。
    pause
    exit /b 1
)

if not exist .venv (
    echo 正在创建虚拟环境...
    python -m venv .venv
)

set MIRROR=https://pypi.tuna.tsinghua.edu.cn/simple

echo 正在升级 pip...
.venv\Scripts\python.exe -m pip install --upgrade pip -i %MIRROR% --timeout 60

echo 正在安装 dlib（conda-forge 预编译包，约 2.6MB）...
.venv\Scripts\python.exe scripts\setup_dlib_from_conda.py
if errorlevel 1 (
    echo dlib 安装失败。
    pause
    exit /b 1
)

echo 正在安装其余依赖（清华镜像）...
.venv\Scripts\python.exe -m pip install -r requirements.txt -i %MIRROR% --timeout 60
if errorlevel 1 (
    echo 依赖安装失败，请检查网络后重试。
    pause
    exit /b 1
)

echo.
echo 安装完成！双击 run.bat 启动程序。
pause
