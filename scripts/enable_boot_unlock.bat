@echo off
rem ============================================================
rem  可选功能：开机直接进入锁屏界面，让人脸解锁覆盖开机场景
rem ============================================================
rem 原理：设置 Windows 自动登录（免输密码进系统），登录后 6 秒内
rem       自动锁定，于是开机后停在“锁屏界面”，由本程序识脸解锁。
rem
rem ⚠ 风险提示（请认真阅读）：
rem   1. 自动登录密码将以明文形式保存在注册表 HKLM\...\Winlogon 下，
rem      任何管理员权限的程序都能读到。
rem   2. 开机自动登录后、锁定前存在约几秒的桌面可见窗口。
rem   3. 微软账户开启“动态锁”或修改密码后需重新运行本脚本。
rem 如果无法接受上述风险，请勿使用此脚本（核心功能不受影响）。
rem ============================================================
net session >nul 2>&1
if errorlevel 1 (
    echo 请右键本文件选择“以管理员身份运行”。
    pause
    exit /b 1
)

set /p USER_NAME=请输入要自动登录的用户名（微软账户邮箱或本地账户名）：
if "%USER_NAME%"=="" (
    echo 用户名不能为空。
    pause
    exit /b 1
)
set /p USER_PASS=请输入该账户的密码：
set /p USER_DOMAIN=请输入计算机名或域名（本地账户直接回车即可）：

if "%USER_DOMAIN%"=="" set USER_DOMAIN=%COMPUTERNAME%

reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon" /v AutoAdminLogon /t REG_SZ /d 1 /f
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon" /v DefaultUserName /t REG_SZ /d "%USER_NAME%" /f
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon" /v DefaultDomainName /t REG_SZ /d "%USER_DOMAIN%" /f
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon" /v DefaultPassword /t REG_SZ /d "%USER_PASS%" /f

rem 登录后约 6 秒自动锁定，进入锁屏界面
powershell -NoProfile -Command "$a = New-ScheduledTaskAction -Execute 'rundll32.exe' -Argument 'user32.dll,LockWorkStation'; $t = New-ScheduledTaskTrigger -AtLogOn; $t.Delay = (New-TimeSpan -Seconds 6); Register-ScheduledTask -TaskName 'FaceUnlockBootLock' -Action $a -Trigger $t -Force | Out-Null"
if errorlevel 1 (
    echo 创建“登录后立即锁定”计划任务失败，请检查系统权限。
    pause
    exit /b 1
)

echo.
echo 已启用。重启电脑后：自动登录 -> 6 秒内自动锁定 -> 人脸解锁。
echo 若要关闭该功能，请运行 disable_boot_unlock.bat。
pause
