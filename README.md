# FaceUnlock 人脸识别自动解锁电脑

为**不支持 Windows Hello 人脸识别**的普通摄像头提供“看一眼就解锁”的功能。

## 功能

- ✅ **锁屏自动识脸解锁**：手动锁屏（Win+L）、自动锁屏（空闲超时、合盖/睡眠后需要登录）时，程序自动打开摄像头识别人脸，匹配成功即自动输入凭据解锁。
- ✅ **开机自启**：开启后写入注册表 Run 键，重启电脑自动运行，常驻托盘。
- ✅ **一键开启/关闭**：关闭后删除自启项，**重启电脑也不会自动开启**；再次开启即可恢复。
- ✅ **系统托盘常驻**：关闭主窗口只隐藏到托盘，程序持续运行。
- ✅ **锁屏自测**：一键锁定电脑并验证整条链路是否可用。
- ✅ **凭据安全存储**：Windows DPAPI 加密（仅当前用户可解密）。

## 工作原理

1. 通过 Windows WTS 会话通知监听锁屏/解锁事件（实时）；
2. 锁屏后打开摄像头，用 dlib 人脸识别（128 维特征 + 欧氏距离比对，默认阈值 0.5，需连续 2 帧命中防止误判）；
3. 匹配成功 → 用 `SendInput` 向锁屏界面输入已保存的凭据并回车；
4. 轮询会话状态确认解锁成功。

> 技术要点：锁屏界面接受 `SendInput` 的字符输入，但 **Enter 必须用扫描码（scan code 0x1C）发送**，虚拟键码在锁屏上无效（这是社区验证过的经验，例如 [StackOverflow 讨论](https://stackoverflow.com/questions/76611721/why-sendinput-is-not-working-for-enter-key-on-lock-screen)）。

## 环境要求

- Windows 10 / 11（64 位）
- Python 3.10 – 3.12（用于创建虚拟环境）
- 可用的普通摄像头（笔记本内置 / USB 摄像头均可）

## 安装

```bat
:: 双击，或在命令行执行（需联网，全程走国内镜像，几分钟内完成）
install_deps.bat
```

脚本会自动：
1. 创建 `.venv` 虚拟环境并升级 pip（清华镜像）；
2. 安装 dlib —— 从 conda-forge 下载**预编译 CPU 版**（约 2.6MB）解压进环境
   （脚本 `scripts\setup_dlib_from_conda.py`，优先使用 `wheels\` 里已打包的 zip）；
3. 用清华 PyPI 镜像安装其余依赖（face-recognition、opencv-python、pystray 等）。

> 为什么不用 `pip install dlib`？Windows 上 dlib 官方 PyPI 自 19.8.1 后不再提供预编译 wheel，
> 源码编译需要 VS Build Tools。本项目采用 conda-forge 的预编译包（纯 Python 层面即可解压使用）。

> **锁屏输入需要安装 Interception 驱动（一次性，管理员权限，需重启一次）**：
> 普通的 `SendInput` 受 Windows UIPI 权限隔离限制，无法向锁屏安全桌面注入按键
> （本机已实测，普通与管理员权限均无效）。程序内置 Interception 内核级键盘注入，
> 需先运行一次 `lib\interception\Interception\command line installer\install-interception.exe /install`
> （自动弹出 UAC），然后**重启电脑**使驱动生效。若未安装驱动，程序会自动退回
> SendInput 模式（此时锁屏自动解锁不可用，仅普通界面输入可用）。

## 使用

1. 双击 `run.bat` 启动程序（弹出主界面，常驻托盘）。
2. 点击 **「录入人脸…」**，正对摄像头，点击“开始录入”，等待自动采集 5 张样本。
3. 点击 **「设置解锁凭据…」**，输入锁屏界面需要输入的 **Windows 账户密码或 PIN**（DPAPI 加密保存）。
4. 点击 **「开启自动解锁（含开机自启）」**。
5. 点击 **「锁屏自测」** 验证：电脑立即锁定 → 识脸 → 自动解锁。

> 命令行方式：
> ```bat
> python run_face_unlock.py --status     :: 查看状态
> python run_face_unlock.py --enable     :: 开启（含自启）
> python run_face_unlock.py --disable    :: 关闭（移除自启）
> ```

## 开机即锁屏（可选，覆盖“开机解锁界面”场景）

**默认情况**：程序在用户登录后自动运行，因此**开机后第一次登录界面**（尚未登录进系统前）无法识脸，需手动输入一次。之后所有锁屏均可识脸解锁。

若希望**开机后直接停在锁屏界面，并由人脸解锁**，可运行（需管理员权限）：

```
scripts\enable_boot_unlock.bat
```

原理：设置 Windows 自动登录 → 登录后 6 秒内自动锁定 → 停在锁屏界面 → 程序识脸解锁。

> ⚠️ **风险提示**：该脚本会把登录密码以明文存在注册表（HKLM Winlogon），且开机后存在约几秒桌面可见窗口。无法接受请勿使用；关闭运行 `scripts\disable_boot_unlock.bat`。

> 更彻底的方案是基于 Windows Credential Provider 的实现（在登录前即可识脸），例如 [EthanZer0/FaceLogin](https://github.com/EthanZer0/FaceLogin)，但那需要编译注册 COM 组件，本程序未采用。

## 常见问题

| 问题 | 处理 |
| --- | --- |
| dlib 安装失败 | 查看 `wheels\` 目录；手动下载 [dlib-20.0.1-cpu_py312h8d69d7c_0.conda](https://conda.anaconda.org/conda-forge/win-64/dlib-20.0.1-cpu_py312h8d69d7c_0.conda) 放入后重跑 |
| 打不开摄像头 | 检查摄像头驱动；Windows 设置 → 隐私 → 相机 → 允许桌面应用访问相机 |
| 能输密码但解锁失败 | 确认锁屏默认登录方式与录入凭据一致（设置了 PIN 则锁屏默认输 PIN；否则为账户密码） |
| 输入无反应 | 在 `%APPDATA%\FaceUnlock\profile.json` 中把 `type_mode` 改为 `scancode` 后重启程序 |
| 解锁不够灵敏 | 调大 `tolerance`（如 0.55）；误解锁 | 调小（如 0.45） |
| 想看运行日志 | `%APPDATA%\FaceUnlock\face_unlock.log` |

## 打包为 exe（可选）

```
build_exe.bat
```

生成 `dist\FaceUnlock.exe`（dlib 体积大，约 200MB 属正常）。打包后自启项自动指向 exe 本身。

## 安全说明

- 解锁凭据经 DPAPI（用户级）加密保存于 `%APPDATA%\FaceUnlock\profile.json`，与 Windows 自动登录的存储方式相比略安全，但仍属于“以本用户身份运行的程序可解密”的级别。
- 若密码泄露风险敏感，建议改用专用 PIN，或不要使用人脸解锁存放重要信息。
- 该方案本质是“识脸后自动输入凭据”，安全性低于 Windows Hello 的硬件安全模块方案，请按需权衡。

## 目录结构

```
FaceUnlock/
├── run_face_unlock.py        # 程序入口
├── faceunlock/
│   ├── config.py             # 配置读写
│   ├── secure_store.py       # DPAPI 加解密
│   ├── camera.py             # 摄像头采集
│   ├── face.py               # 人脸编码/比对
│   ├── session.py            # 锁屏事件监听
│   ├── input_inject.py       # SendInput 键盘注入
│   ├── unlock_agent.py       # 解锁核心流程
│   ├── startup.py            # 开机自启注册
│   ├── tray.py               # 系统托盘
│   └── gui.py                # 主界面
├── scripts/
│   ├── enable_boot_unlock.bat   # 可选：开机即锁屏
│   └── disable_boot_unlock.bat
├── install_deps.bat
├── run.bat
└── build_exe.bat
```
