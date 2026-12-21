"""只用临时数据库与模拟浏览器检查本地启动器。"""

import io
import json
import sys
from unittest.mock import MagicMock, Mock

import pytest
import uvicorn

import app
from island import DEFAULT_PORT, api, installation_id


def test_environment_check(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["app.py", "--check"])
    monkeypatch.setenv("INTERVIEW_DB", str(tmp_path / "not-created.db"))
    assert app.main() == 0
    assert not (tmp_path / "not-created.db").exists()
    monkeypatch.setattr(app.importlib.metadata, "version", lambda name: "0.0.1")
    assert app.main() == 1


def test_health_identity(client, tmp_path, monkeypatch):
    path = tmp_path / "test.sqlite3"
    monkeypatch.setenv("INTERVIEW_DB", str(path))
    info = client.get("/api/health").json()
    assert info["installation"] == installation_id() and str(tmp_path) not in str(info)

    def respond(url, timeout):
        assert url.endswith("/api/health")
        return io.BytesIO(json.dumps(info).encode())

    monkeypatch.setattr(app.urllib.request, "build_opener", lambda *_: Mock(open=respond))
    assert app.probe("http://127.0.0.1:8503")
    monkeypatch.setenv("INTERVIEW_DB", str(tmp_path / "other.db"))
    assert not app.probe("http://127.0.0.1:8503")


@pytest.mark.parametrize("open_page,same", [(True, True), (False, False), (True, False)])
def test_busy_port_uses_right_instance(monkeypatch, open_page, same):
    monkeypatch.setattr(sys, "argv", ["app.py"] + (["--open"] if open_page else []))
    sock = MagicMock()
    sock.return_value.__enter__.return_value.bind.side_effect = [OSError("busy"), None]
    monkeypatch.setattr(app.socket, "socket", sock)
    monkeypatch.setattr(app, "probe", lambda url: same)
    launch = Mock()
    create = Mock()
    browser = Mock()
    monkeypatch.setattr(app.threading, "Thread", Mock())
    monkeypatch.setattr(api, "create_app", create)
    monkeypatch.setattr(uvicorn, "run", launch)
    monkeypatch.setattr(app.webbrowser, "open", browser)
    result = app.main()
    assert result == (0 if open_page else 1)
    if same:
        browser.assert_called_once_with(f"http://127.0.0.1:{DEFAULT_PORT}")
    else:
        browser.assert_not_called()
    if not open_page or same:
        create.assert_not_called()
        launch.assert_not_called()
    else:
        launch.assert_called_once()
        assert launch.call_args.kwargs["port"] == DEFAULT_PORT + 1
        assert launch.call_args.kwargs["host"] == "127.0.0.1"
