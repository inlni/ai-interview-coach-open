from scripts.sources import OUTPUT, render


def test_source_catalog_matches_bank():
    assert OUTPUT.read_text("utf-8") == render(), "请运行 python scripts/sources.py 更新题目来源"
