import json
from collections import Counter

import pytest

from island.bank import (
    BANK,
    DAY,
    ROLES,
    analyze,
    extract_terms,
    load_bank,
    schedule,
    select_plan,
    valid_source,
)
from scoring import evaluate


def test_bank_inventory():
    assert len(BANK) >= 644
    assert len(ROLES) >= 22
    assert all(
        {q["level"] for q in BANK.values() if q["direction"] == role and q.get("source")} == {1, 2, 3}
        for role in ROLES
    )
    assert set(ROLES) >= {
        "前端",
        "后端",
        "Agent",
        "产品经理",
        "用户运营",
        "AI 产品经理",
        "嵌入式开发",
        "iOS 开发",
    }
    assert min(Counter(q["direction"] for q in BANK.values()).values()) >= 20
    assert set(BANK).isdisjoint({3, 4, 5, 6, 7, 19})  # 历史题号保留，防止进度错位。
    for q in BANK.values():
        assert len(q["reference"]) >= 15
        assert len(q["concepts"]) >= 2
        assert not q.get("case") and valid_source(q["source"])
        assert q["tags"]
        assert len(set(q["concepts"])) == len(q["concepts"])


def test_all_offline_rubrics_have_examples():
    # 回归约束只验证同义词组标注是否完整，不代表语义判断能力。
    for i, q in BANK.items():
        review = evaluate(q, q["reference"])
        assert review["missing"] == [], i
        assert review["score"] >= 70, i
        echoed = evaluate(q, q["question"])
        assert echoed["score"] == 0, i


def test_validator_rejects_conflicting_data(tmp_path):
    f = tmp_path / "q.json"
    original = BANK[1]
    for data in (
        [original, original],
        [original, dict(original, id=99)],
        [dict(original, concepts=["好|"])],
        [dict(original, source={"url": "http://example.org", "title": "示例", "section": "一个小节"})],
    ):
        f.write_text(json.dumps({"questions": data}), encoding="utf8")
        with pytest.raises(ValueError):
            load_bank(f)


@pytest.mark.parametrize(
    "jd,role",
    [
        ("前端实习生", "前端"),
        ("智能体开发 Agent", "Agent"),
        ("数据分析实习 SQL", "数据分析"),
        ("ASP.NET Core、C# 和 LINQ", "C# 开发"),
        ("PHP-FPM Composer", "PHP 开发"),
        ("AI 产品经理", "AI 产品经理"),
        ("Java 后端，Spring Boot", "Java 开发"),
        ("Swift iOS 工程师", "iOS 开发"),
        ("Go 微服务", "Go 开发"),
        ("嵌入式开发 STM32", "嵌入式开发"),
        ("社群运营", "用户运营"),
        ("Python 开发 FastAPI", "Python 开发"),
        ("算法工程师 机器学习", "机器学习算法"),
    ],
)
def test_match_directions(jd, role):
    result = analyze("", jd)
    assert result["roles"][0] == role
    assert any(q["direction"] == role and set(q["tags"]) & set(result["jd"]) for q in BANK.values())


def test_terms_boundaries_and_privacy():
    words = extract_terms("JavaScript、ＤＪＡＮＧＯ、C++ 和 Redis")
    assert "Java" not in words and "Go" not in words
    assert "JavaScript" in words and "C++" in words
    assert analyze("学校名字，假名，不用于匹配。", "") == {"resume": [], "jd": [], "roles": []}
    assert analyze("", "前端实习生")["roles"] == ["前端"]


def test_selection_focus_and_variety():
    pool = [q for q in BANK.values() if q["direction"] == "Java 开发"]
    plans = select_plan(pool, {}, 5, 1000, "seed", ["集合"], ["Java", "Spring"], True)
    assert plans == select_plan(pool, {}, 5, 1000, "seed", ["集合"], ["Java", "Spring"], True)
    assert all("Spring" in BANK[p["id"]]["tags"] for p in plans)
    assert len({p["id"] for p in plans}) == 5
    assert len({BANK[p["id"]]["topic"] for p in plans}) >= 2
    marked = pool[-1]["id"]
    review = {marked: {"attempts": 1, "due": 10, "last_score": 15, "review": True}}
    assert select_plan(pool, review, 1, 2000, "seed")[0]["id"] == marked


def test_spaced_review():
    t = 1_800_000_000
    assert schedule({}, 69, t) == {"streak": 0, "gap": 0, "due": t, "review": 1}
    memory = {}
    for delta in [1, 3, 7, 14, 30, 60, 60]:
        memory = schedule(memory, 85, t)
        assert memory["gap"] == delta and memory["due"] == t + DAY * delta and not memory["review"]
        assert schedule(memory, 100, t + 10) == memory
        t = memory["due"]
    assert schedule(memory, 70, t)["gap"] == 1
    assert schedule(memory, 40, t)["review"] == 1
