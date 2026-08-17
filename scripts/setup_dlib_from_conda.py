"""把 dlib（conda-forge 预编译，cp312）解压进 .venv 的 site-packages。

优先使用项目 wheels/ 下已打包好的纯 zip（无需额外依赖）；
否则在线下载 conda-forge 包（约 2.6MB）并用 zstandard 解压。
"""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(PROJ, ".venv", "Lib", "site-packages")
ZIP_PATH = os.path.join(PROJ, "wheels", "dlib-20.0.1-cp312-win_amd64.zip")
CONDA_PKG = os.path.join(PROJ, "wheels", "dlib-20.0.1-cpu_py312h8d69d7c_0.conda")
CONDA_URL = "https://conda.anaconda.org/conda-forge/win-64/dlib-20.0.1-cpu_py312h8d69d7c_0.conda"
PY = os.path.join(PROJ, ".venv", "Scripts", "python.exe")


def already_installed() -> bool:
    return os.path.exists(os.path.join(SITE, "_dlib_pybind11.cp312-win_amd64.pyd"))


def extract_zip():
    print("解压 dlib zip...")
    with zipfile.ZipFile(ZIP_PATH) as z:
        z.extractall(SITE)
    print("完成（zip 方式）")


def extract_conda():
    print("下载 conda-forge dlib 包（约 2.6MB）...")
    if not os.path.exists(CONDA_PKG) or os.path.getsize(CONDA_PKG) < 1_000_000:
        req = urllib.request.Request(CONDA_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=180) as r, open(CONDA_PKG, "wb") as f:
            while True:
                c = r.read(1 << 20)
                if not c:
                    break
                f.write(c)
    print("解压中（需要 zstandard）...")
    try:
        import zstandard  # noqa
    except ImportError:
        subprocess.run(
            [PY, "-m", "pip", "install", "-i", "https://pypi.tuna.tsinghua.edu.cn/simple", "--timeout", "60", "zstandard"],
            check=True,
        )
        import zstandard
    with zipfile.ZipFile(CONDA_PKG) as z:
        data = z.read("pkg-dlib-20.0.1-cpu_py312h8d69d7c_0.tar.zst")
    dctx = zstandard.ZstdDecompressor()
    with dctx.stream_reader(io.BytesIO(data)) as rr:
        with tarfile.open(fileobj=rr, mode="r|") as tf:
            for m in tf:
                if not m.isfile():
                    continue
                rel = m.name
                if rel.startswith("Lib/site-packages/"):
                    dest = os.path.join(SITE, rel[len("Lib/site-packages/"):])
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    with open(dest, "wb") as f:
                        f.write(tf.extractfile(m).read())
    print("完成（conda 包方式）")


def main() -> int:
    if already_installed():
        print("dlib 已安装，跳过。")
        return 0
    os.makedirs(os.path.dirname(ZIP_PATH), exist_ok=True)
    if os.path.exists(ZIP_PATH):
        extract_zip()
    else:
        extract_conda()
    p = subprocess.run([PY, "-c", "import dlib; print(dlib.__version__)"], capture_output=True, text=True)
    if p.returncode != 0:
        print("dlib 导入失败：", p.stderr)
        return 1
    print(f"dlib 导入成功：{p.stdout.strip()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
