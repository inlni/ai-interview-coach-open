"""可选服务入口。默认只监听本机，外部部署请在反向代理后显式配置域名与 TLS。"""

import os

import uvicorn

from island import DEFAULT_PORT
from island.api import create_app

app = create_app()

if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.getenv("INTERVIEW_BIND", "127.0.0.1"),
        port=int(os.getenv("PORT", str(DEFAULT_PORT))),
        access_log=False,
        proxy_headers=False,
    )
