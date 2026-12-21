"""发布包无需个人配置即可运行，并保留预构建资源和相应许可。"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_blank_config_example():
    cfg = json.loads((ROOT / "server_config.example.json").read_text("utf8"))
    assert cfg == {"provider": "zhipu", "api_key": "", "model": ""}


def test_packaged_web_assets():
    dist = ROOT / "web" / "dist"
    html = (dist / "index.html").read_text("utf8")
    assets = re.findall(r'(?:src|href)="/(assets/[^"]+)"', html)
    assert {Path(name).suffix for name in assets} >= {".js", ".css"}
    for name in assets:
        assert (dist / name).is_file()
    for icon in (ROOT / "web" / "public").iterdir():
        if icon.is_file():
            assert (dist / icon.name).read_bytes() == icon.read_bytes()


def test_bundled_license_notices():
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text("utf8")
    for holder in ("Yuxi (Evan) You", "Lucide Icons and Contributors", "Cole Bemis", "Vite contributors"):
        assert holder in notices
    assert (ROOT / "LICENSE").is_file()
