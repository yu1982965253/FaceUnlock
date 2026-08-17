@echo off
rem 关闭“开机自动登录并立即锁定”（恢复系统默认开机行为）
net session >nul 2>&1
if errorlevel 1 (
    echo 请右键本文件选择“以管理员身份运行”。
    pause
    exit /b 1
)

reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon" /v AutoAdminLogon /t REG_SZ /d 0 /f
reg delete "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon" /v DefaultPassword /f >nul 2>&1
schtasks /Delete /TN "FaceUnlockBootLock" /F >nul 2>&1

echo 已关闭开机自动登录与开机即锁定。重启后恢复默认开机登录方式。
pause
