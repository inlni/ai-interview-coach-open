"""在临时目录里运行浏览器端到端测试，隔离用户资料，并禁止模型外呼。"""

import os
import sys
import tempfile
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from unittest.mock import Mock

    import scoring
    from island.api import create_app

    with tempfile.TemporaryDirectory(prefix="island-browser-") as directory:
        scoring.ROOT = Path(directory)
        os.environ.pop("INTERVIEW_API_KEY", None)
        scoring.requests.post = Mock(side_effect=AssertionError("浏览器测试不能请求外部模型"))
        api = create_app(Path(directory) / "test.sqlite3")
        uvicorn.run(api, host="127.0.0.1", port=18612, access_log=False, log_level="warning")


if __name__ == "__main__":
    main()
