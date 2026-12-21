"""从公开接口验证整轮面试、权限与恢复。所有文件和模型均在测试环境隔离。"""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi.testclient import TestClient

from island.api import create_app
from island.bank import BANK, ROLES
from island.store import connect

HEADERS = {"X-Interview-Island": "1"}
CREDS = {"handle": "Island_User", "password": "only-a-test-passphrase"}


def session(c, **config):
    res = c.post("/api/runs", json=config)
    assert res.status_code == 200, res.text
    r = res.json()
    assert len(r["plan"]) == r["config"]["count"] == len({s["id"] for s in r["plan"]})
    return "/api/runs/" + r["id"], r


def send(c, url, text="", pos=0, turn=0, **kw):
    return c.post(
        url + "/answer",
        json=dict(
            pos=pos,
            answer=text,
            stage="answer" if not turn else "follow",
            round_index=max(0, turn - 1),
            **kw,
        ),
    )


def read(c):
    return c.get("/api/state").json()


def test_history_by_question_only_own_visible_answers(client, client_factory):
    url, r = session(client, count=2, follow=False)
    qid = r["plan"][0]["id"]
    path = f"/api/questions/{qid}/history"
    send(client, url, "未结束")
    assert client.get(path).json() == []
    assert client.get("/api/questions/999999/history").status_code == 404
    client.post(url + "/finish")
    assert client.get(path).json()[0]["detail"]["answer"] == "未结束"
    for i in range(7):
        addr, _ = session(client, kind="practice", qids=[qid])
        send(client, addr, "练习记录 " + str(i))
    history = client.get(path).json()
    assert len(history) == 6
    assert [row["detail"]["answer"] for row in history] == [
        "练习记录 " + str(i) for i in reversed(range(1, 7))
    ]
    assert client_factory().get(path).json() == []
    assert client.delete(addr).status_code == 200
    assert client.get(path).json()[0]["detail"]["answer"] == "练习记录 5"


def test_browser_session_survives_same_database_move(tmp_path):
    from island.store import COOKIE, digest

    first = tmp_path / "first.sqlite3"
    app = create_app(first, static=False)
    assert app.state.cookie == COOKIE + "_" + digest(str(first.resolve()))[:12]
    c = TestClient(app, headers=HEADERS)
    c.get("/api/boot")
    c.patch("/api/marks/14", json={"note": "迁移保留"})
    second = tmp_path / "second.sqlite3"
    first.rename(second)
    another_app = create_app(second, static=False)
    assert another_app.state.cookie == app.state.cookie
    other = TestClient(another_app, headers=HEADERS, cookies=c.cookies)
    assert read(other)["memory"]["14"]["note"] == "迁移保留"
    assert create_app(tmp_path / "separate.sqlite3", static=False).state.cookie != app.state.cookie


def test_rounds_once_and_retry(client):
    url, r = session(client, count=2, follow_depth=3)
    qid = r["plan"][0]["id"]
    assert send(client, url, "  ").status_code == 400
    assert client.post(url + "/finish").status_code == 400
    prompts = []
    for t, a in enumerate(["我还没想好", "换一种说法", BANK[qid]["reference"]]):
        res = send(client, url, a, turn=t, seconds=5)
        assert res.status_code == 200
        rr = res.json()
        assert rr["cursor"] == 0 and rr["answers"] == []
        p = rr["pending"]
        assert "feedback" not in p and "initial_missing" not in p
        assert len(p.get("rounds", [])) == t
        assert p["follow_up"] not in prompts
        prompts.append(p["follow_up"])
        assert send(client, url, a, turn=t).status_code == 409
        assert client.get(url).json()["pending"] == p
        assert read(client)["activity"] == []
    rr = send(client, url, "可以用测试来比较差异。", turn=3, seconds=7).json()
    assert rr["cursor"] == 1 and rr["pending"] is None
    assert rr["answers"] == [] and not rr["closed"]
    assert send(client, url, "重复提交", turn=3).status_code == 409
    closed = client.post(url + "/finish").json()
    assert closed["closed"] and closed["cursor"] == 1
    answer = closed["answers"][0]
    assert answer["seconds"] == 22 and len(answer["rounds"]) == 2
    assert answer["initial_missing"] and not answer["feedback"]["missing"]
    assert answer["feedback"]["score"] >= 70
    assert client.post(url + "/finish").json() == closed
    state = read(client)
    assert len(state["activity"]) == state["memory"][str(qid)]["attempts"] == 1
    assert state["memory"][str(qid)]["gap"] == 1


def test_skip_then_finish_while_pending(client):
    url, _ = session(client, count=4, follow_depth=3)
    send(client, url, skip=True)
    qid = client.get(url).json()["plan"][1]["id"]
    send(client, url, BANK[qid]["reference"], pos=1)
    send(client, url, "补充一句", pos=1, turn=1)
    done = client.post(url + "/finish").json()
    assert done["cursor"] == 2 and done["closed"]
    a, b = done["answers"]
    assert a["skipped"] and a["feedback"]["score"] == 0
    assert b["follow_skipped"] and b["rounds"][0]["answer"] == "补充一句"
    assert read(client)["memory"][str(a["qid"])]["review"] == 1
    assert len(read(client)["activity"]) == 2


def test_skip_follow_persists_grade(client):
    url, r = session(client, count=1, follow_depth=3)
    qid = r["plan"][0]["id"]
    send(client, url, BANK[qid]["reference"])
    closed = send(client, url, turn=1, skip=True).json()
    assert closed["closed"] and closed["answers"][0]["feedback"]["score"] >= 70
    assert closed["answers"][0]["follow_skipped"]


@pytest.mark.parametrize("manual", [True, False])
def test_local_fallback_sticks_across_rounds_and_reload(client, no_online_service, manual):
    url, _ = session(client, count=2, follow_depth=2, mode="zhipu")
    post = no_online_service
    post.side_effect = None
    post.return_value.status_code = 429
    post.return_value.json.return_value = {"error": {"code": "1305"}}
    first = send(client, url, "第一次回答", local_only=manual, key="test-value").json()
    assert first["config"]["mode"] == "local"
    if not manual:
        assert "1305" in first["pending"]["follow_issue"]
    assert client.get(url).json()["config"]["mode"] == "local"
    send(client, url, "补充一", turn=1, key="test-value")
    send(client, url, "补充二", turn=2, key="test-value")
    send(client, url, "第二题", pos=1, key="test-value")
    report = client.post(url + "/finish").json()
    assert [a["feedback"]["mode"] for a in report["answers"]] == ["local", "local"]
    assert post.call_count == (0 if manual else 1)
    assert "test-value" not in client.get("/api/export").text
    if not manual:
        assert "1305" in report["answers"][0]["rounds"][0]["issue"]


def test_all_roles_no_unsourced_auto_draw(client):
    for role in ROLES:
        _, r = session(client, count=20, role=role)
        assert all(BANK[x["id"]]["direction"] == role and BANK[x["id"]].get("source") for x in r["plan"])
    _, r = session(client, kind="practice", qids=[13, 13, 14])
    assert r["config"]["instant"] and not r["config"]["follow"]
    assert [x["id"] for x in r["plan"]] == [13, 14]


@pytest.mark.parametrize(
    "body",
    [
        {"role": "不存在的岗位"},
        {"qids": [1]},
        {"kind": "practice", "qids": [0]},
        {"kind": "practice", "qids": [4]},
        {"level": 4},
        {"mode": "server"},
        {"mode": "custom"},
        {"count": 0},
        {"count": 21},
        {"follow_depth": 4},
    ],
)
def test_reject_bad_config(client, body):
    assert client.post("/api/runs", json=body).status_code in (400, 422)
    assert not read(client)["runs"]


def test_remove_and_recalculate(client):
    urls = []
    for a in (BANK[8]["reference"], "我不知道"):
        url, _ = session(client, kind="practice", qids=[8])
        urls.append(url)
        send(client, url, a)
    assert read(client)["memory"]["8"]["last_score"] == 0
    client.patch("/api/marks/8", json={"note": "重读", "favorite": True, "review": True})
    m = client.delete(urls[1]).json()["memory"]["8"]
    assert m["review"] and m["favorite"] and m["note"] == "重读"
    assert m["last_score"] == m["best"] >= 70 and m["attempts"] == 1
    client.patch("/api/marks/8", json={"review": False})
    m = client.delete(urls[0]).json()["memory"]["8"]
    assert not m["review"] and m["best"] is None and m["note"] == "重读" and m["favorite"]


def test_two_users_and_tokens(client, client_factory, tmp_path):
    a, b = client, client_factory()
    old = dict(a.cookies)
    uid = read(a)["user"]["id"]
    url, _ = session(a, kind="practice", qids=[8])
    send(a, url, "仅甲可见")
    a.patch("/api/marks/8", json={"note": "私有笔记", "favorite": True})
    assert a.post("/api/register", json=CREDS).json()["user"]["id"] == uid
    assert dict(a.cookies) != old
    assert b.post("/api/register", json=CREDS).status_code == 409
    assert b.post("/api/login", json={**CREDS, "password": "notvalid"}).status_code == 401
    assert b.get(url).status_code == b.delete(url).status_code == 404
    assert b.post(url + "/finish").status_code == 404
    assert send(b, url, "写入").status_code == 404
    assert read(b)["memory"] == {} and b.get("/api/export").json()["runs"] == []
    with connect(tmp_path / "test.sqlite3") as db:
        value = db.execute("SELECT password FROM users WHERE id=?", (uid,)).fetchone()[0]
        assert CREDS["password"] not in value
    a.post("/api/logout")
    assert a.get(url).status_code == 404
    assert a.get("/api/state", headers={"X-Island-User": str(uid)}).status_code == 401
    a.cookies.clear()
    a.cookies.update(old)
    assert a.get("/api/state").status_code == 401
    assert b.post("/api/login", json=CREDS).status_code == 200
    assert b.get(url).json()["answers"][0]["answer"] == "仅甲可见"
    assert b.delete("/api/data").status_code == 400
    assert read(b)["activity"]
    b.delete("/api/data", headers={"X-Island-Confirm": "clear"})
    assert read(b)["runs"] == [] and read(b)["user"]["handle"] == CREDS["handle"].lower()


def test_login_merge(client):
    c = client
    c.post("/api/register", json=CREDS)
    c.patch("/api/marks/1", json={"note": "旧笔记", "favorite": True})
    c.post("/api/logout")
    c.patch("/api/marks/1", json={"note": "今天的笔记", "review": True})
    url, _ = session(c, kind="practice", qids=[2])
    send(c, url, BANK[2]["reference"])
    state = c.post("/api/login", json={**CREDS, "migrate": True}).json()
    assert state["memory"]["1"]["note"] == "旧笔记\n\n今天的笔记"
    assert state["memory"]["1"]["review"] and state["memory"]["1"]["favorite"]
    assert state["memory"]["2"]["attempts"] == 1
    assert c.get(url).status_code == 200


def test_static_files_and_request_protection(tmp_path):
    c = TestClient(create_app(tmp_path / "static.sqlite3"))
    assert c.get("/").status_code == 200
    assert c.get("/server_config.json").status_code == c.get("/data/island.sqlite3").status_code == 404
    response = c.get("/api/boot")
    assert response.status_code == 200 and response.headers["X-Frame-Options"] == "DENY"
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=strict" in response.headers["set-cookie"].lower()
    assert c.post("/api/runs", json={}).status_code == 403
    assert c.get("/api/state", headers={"Host": "unknown.invalid"}).status_code == 400
    assert (
        c.post(
            "/api/runs", headers={**HEADERS, "Origin": "https://unknown.invalid"}, json={}
        ).status_code
        == 403
    )
    bad = c.post("/api/login", headers=HEADERS, json={"password": "secret"})
    assert bad.status_code == 422 and "secret" not in bad.text


def test_concurrent_submission_only_grades_once(client, monkeypatch):
    import island.practice as practice

    entered = Event()
    release = Event()
    real = practice.evaluate

    def slow(*a, **kw):
        entered.set()
        assert release.wait(timeout=5)
        return real(*a, **kw)

    monkeypatch.setattr(practice, "evaluate", slow)
    url, _ = session(client, count=1, follow=False)
    with ThreadPoolExecutor(max_workers=1) as executor:
        first = executor.submit(send, client, url, "有效回答")
        assert entered.wait(timeout=5)
        try:
            assert send(client, url, "重复请求").status_code == 409
            assert client.patch("/api/marks/2", json={"note": "不阻塞"}).status_code == 200
        finally:
            release.set()
        assert first.result().status_code == 200
    assert len(read(client)["activity"]) == 1
