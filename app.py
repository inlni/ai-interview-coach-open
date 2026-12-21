"""运行 python app.py，或在 Windows 双击「启动面试岛.cmd」。"""

import argparse
import http.client
import importlib.metadata
import importlib.util
import json
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from island import DEFAULT_PORT, installation_id

ROOT = Path(__file__).resolve().parent
MODULES = ("fastapi", "pydantic", "uvicorn", "requests", "python_multipart", "pypdf", "docx")


def dependencies_ready():
    """检查项目依赖的版本范围，首次安装前也能运行。"""
    try:
        from packaging.requirements import Requirement

        for line in (ROOT / "requirements.txt").read_text("utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            dep = Requirement(line)
            if importlib.metadata.version(dep.name) not in dep.specifier:
                return False
        return all(importlib.util.find_spec(name) is not None for name in MODULES)
    except (ImportError, ValueError, OSError):
        return False


class LocalOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def probe(url):
    try:
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}), LocalOnly())
        with direct.open(url + "/api/health", timeout=0.6) as response:
            status = json.loads(response.read(1024))
            return (
                status.get("app") == "interview-island"
                and status.get("installation") == installation_id()
            )
    except (http.client.HTTPException, OSError, ValueError, AttributeError):
        return False


def open_ready(url):
    for _ in range(80):
        if probe(url):
            webbrowser.open(url)
            return
        time.sleep(0.15)


def main():
    parser = argparse.ArgumentParser(description="面试岛本地服务")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--open", action="store_true", help="就绪后打开浏览器")
    parser.add_argument("--check", action="store_true", help="只检查项目依赖")
    args = parser.parse_args()
    if sys.version_info < (3, 11):  # noqa: UP036 - 首次启动可能来自旧解释器
        print("请使用 Python 3.11 或更高版本，推荐 3.14。")
        return 2
    if not dependencies_ready():
        if not args.check:
            print("缺少依赖，请运行 python -m pip install -r requirements.txt")
        return 1
    if args.check:
        return 0
    if not (ROOT / "web" / "dist" / "index.html").is_file():
        print("缺少前端构建文件，请按 README 中的说明重新构建 web/dist。")
        return 1
    if not 1 <= args.port <= 65535:
        parser.error("端口必须在 1 至 65535 之间。")
    host = "127.0.0.1"
    port = args.port
    for port in range(args.port, min(args.port + 20, 65536)):
        url = f"http://{host}:{port}"
        with socket.socket() as sock:
            try:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                sock.bind((host, port))
                break
            except OSError:
                if probe(url):
                    print("面试岛已在运行", url)
                    if args.open:
                        webbrowser.open(url)
                    return 0
            if not args.open:
                print(f"端口 {port} 已被占用，请换一个端口。")
                return 1
    else:
        print("未找到可用端口。")
        return 1

    import uvicorn

    from island.api import create_app

    application = create_app()
    print(f"面试岛  {url}\n请保留此窗口，按 Ctrl+C 停止。", flush=True)
    if args.open:
        threading.Thread(target=open_ready, args=(url,), daemon=True).start()
    uvicorn.run(application, host=host, port=port, access_log=False, proxy_headers=False)
    return 0


if __name__ == "__main__":
    if "streamlit" in sys.modules:
        import streamlit as st

        st.info("面试岛已升级，请双击项目下的「启动面试岛.cmd」，或在终端运行 python app.py --open。")
    else:
        sys.exit(main())
