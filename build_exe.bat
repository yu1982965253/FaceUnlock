@echo off
rem 打包为独立 exe（可选）。生成 dist\FaceUnlock.exe
cd /d "%~dp0"

if not exist .venv\Scripts\python.exe (
    echo 请先运行 install_deps.bat 安装依赖。
    pause
    exit /b 1
)

.venv\Scripts\python.exe -m pip install pyinstaller
if errorlevel 1 (
    echo pyinstaller 安装失败。
    pause
    exit /b 1
)

.venv\Scripts\pyinstaller --noconfirm --clean --onefile --noconsole --name FaceUnlock ^
    --hidden-import face_recognition ^
    --hidden-import face_recognition_models ^
    run_face_unlock.py

if errorlevel 1 (
    echo 打包失败。
    pause
    exit /b 1
)

echo.
echo 打包完成：dist\FaceUnlock.exe
echo 提示：dlib 体积较大，exe 约 200MB 属正常现象；如需更小体积可改用 --onedir。
pause
