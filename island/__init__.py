"""面试岛的题库、练习与复盘服务。"""

import hashlib
import os
from pathlib import Path

DEFAULT_PORT = 8503


def database_path(path=None):
    return Path(
        path
        or os.getenv("INTERVIEW_DB")
        or Path(__file__).resolve().parents[1] / "data" / "island.sqlite3"
    )


def installation_id(path=None):
    """启动器只复用当前目录的实例，不能打开另一份副本的用户档案。"""
    location = os.path.normcase(str(database_path(path).resolve()))
    return hashlib.sha256(location.encode("utf-8")).hexdigest()[:16]
