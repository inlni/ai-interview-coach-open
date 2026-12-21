import io
import json

from docx import Document
from pypdf import PdfWriter


def restore(c, raw):
    return c.post(
        "/api/restore", headers={"X-Island-Confirm": "restore"}, files={"file": ("copy.json", raw)}
    )


def upload(c, name, data):
    return c.post("/api/extract", files={"file": (name, data)})


def test_resume_file_and_data_minimization(client):
    c = client
    text = "新同学的个人资料；Python、MySQL 和 FastAPI"
    assert upload(c, "cv.txt", text.encode("gb18030")).json()["text"] == text
    doc = Document()
    doc.add_paragraph("新同学的个人资料")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "Python FastAPI"
    stream = io.BytesIO()
    doc.save(stream)
    content = upload(c, "简历.DOCX", stream.getvalue()).json()
    assert content["text"] == "新同学的个人资料\nPython FastAPI"
    result = c.post("/api/match", json={"resume": text, "jd": "Python 开发"}).json()
    assert "新同学" not in str(result)
    assert result["roles"][0] == "Python 开发"
    r = c.post(
        "/api/runs",
        json={
            "kind": "targeted",
            "role": "Python 开发",
            "skills": [text, *result["resume"]],
            "job_skills": result["jd"],
        },
    ).json()
    assert r["config"]["skills"] == result["resume"]
    assert "新同学" not in c.get("/api/export").text
    assert upload(c, "长.md", b"a" * 24001).json()["truncated"]
    assert upload(c, ".exe", b"abc").status_code == 400
    assert upload(c, "fake.docx", b"abcd").status_code == 400
    assert upload(c, "fake.pdf", b"abcd").status_code == 400
    assert upload(c, "huge.txt", b"x" * 5300000).status_code == 413
    assert upload(c, "huge.txt", b"x" * 5400000).status_code == 413


def test_pdf_limits_and_extract(client):
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    pdf = PdfWriter()
    page = pdf.add_blank_page(width=300, height=400)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 10 200 Td (SQL Python) Tj ET")
    page[NameObject("/Contents")] = stream

    def saved():
        f = io.BytesIO()
        pdf.write(f)
        return f.getvalue()

    assert upload(client, "cv.pdf", saved()).json()["text"] == "SQL Python"
    pdf.encrypt("local-test")
    assert upload(client, "locked.pdf", saved()).status_code == 400
    pdf = PdfWriter()
    for _ in range(21):
        pdf.add_blank_page(width=10, height=10)
    assert upload(client, "big.pdf", saved()).status_code == 400


def old_csv():
    return (
        "时间,方向,题目,综合得分,技术准确性,表达清晰度,内容完整性\n"
        "2025-02-02 13:30,通用,请做一下自我介绍。,82.7,85.2,80,83\n"
        "2025-02-02 13:30,通用,请做一下自我介绍。,82.7,85.2,80,83\n"
        "2025-02-02 13:31,通用,请做一下自我介绍。,NaN,85,80,83\n"
        "2025-02-02 13:32,后端,数据库索引的作用和代价是什么？,75,80,75,70\n"
        "2025-02-02 13:35,通用,无关题,90,90,90,90\n"
    ).encode("utf-8-sig")


def import_csv(c):
    return c.post("/api/legacy", files={"file": ("records.csv", old_csv())}).json()


def test_csv_dedup_and_merge(client):
    c = client
    assert import_csv(c) == {"imported": 2, "ignored": 3}
    assert import_csv(c) == {"imported": 0, "ignored": 5}
    creds = {"handle": "test-legacy", "password": "mock-only-csv"}
    c.post("/api/register", json=creds)
    c.post("/api/logout")
    import_csv(c)
    data = c.post("/api/login", json={**creds, "migrate": True}).json()
    assert len(data["activity"]) == 2 and data["memory"]["1"]["last_score"] == 83
    assert data["memory"]["14"]["attempts"] == 1
    assert c.post("/api/legacy", files={"file": ("bad.csv", b"bad,data\n")}).status_code == 400


def test_backup_roundtrip(client, client_factory):
    a, b = client, client_factory()
    a.patch("/api/profile", json={"name": "同学A", "role": "用户运营", "goal": 7})
    import_csv(a)
    a.patch("/api/marks/13", json={"note": "复习一次", "favorite": True, "review": True})
    r = a.post("/api/runs", json={"count": 2, "mode": "deepseek", "follow_depth": 3}).json()
    url = "/api/runs/" + r["id"]
    for turn in range(6):
        stage = turn % 4
        assert a.post(
            url + "/answer",
            json={
                "pos": turn // 4,
                "stage": "follow" if stage else "answer",
                "round_index": max(0, stage - 1),
                "answer": "补答内容" + str(turn),
                "local_only": True,
                "seconds": 100,
            },
        ).is_success
    backup = a.get("/api/export")
    assert "password" not in backup.text and "同学A" not in backup.text
    assert restore(a, backup.content).status_code == 409
    restored = restore(b, backup.content).json()
    assert restored["user"]["goal"] == 7 and restored["user"]["role"] == "用户运营"
    assert restored["memory"]["13"]["note"] == "复习一次" and restored["memory"]["13"]["review"]
    assert len(restored["activity"]) == 3
    run = restored["runs"][0]
    assert run["id"] != r["id"] and run["config"]["mode"] == "local"
    fresh = "/api/runs/" + run["id"]
    assert b.get(fresh).json()["pending"]["rounds"][0]["answer"] == "补答内容5"
    done = b.post(fresh + "/finish").json()
    assert done["closed"] and done["cursor"] == 2
    assert done["answers"][0]["seconds"] == 400
    assert done["answers"][1]["follow_skipped"]
    assert import_csv(b)["imported"] == 0


def test_reject_invalid_backup_without_partial_changes(client, client_factory):
    a, b = client, client_factory()
    r = a.post("/api/runs", json={"count": 2}).json()
    d = a.get("/api/export").json()
    assert restore(b, b"{}").status_code == 400
    d["questions"][str(r["plan"][0]["id"])] = "不同的题库"
    assert restore(b, json.dumps(d)).status_code == 400
    d = a.get("/api/export").json()
    d["runs"][0]["plan"] *= 2
    assert restore(b, json.dumps(d)).status_code == 400
    assert not b.get("/api/state").json()["runs"]
