"""按档案备份练习，用新场次编号恢复，不导出身份凭据或未提交的本页草稿。"""

import json
import secrets
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from island.bank import BANK, ROLES, VOCAB
from island.practice import Setup
from island.store import dump, get_memory, get_run, now, rebuild_memory

MAX_BACKUP = 32 * 1024 * 1024
FORMAT = "interview-island/2"
Timestamp = Annotated[int, Field(ge=946656000, le=4102444800)]
Score = Annotated[int, Field(ge=0, le=100)]
Text = Annotated[str, Field(max_length=5000)]
Label = Annotated[str, Field(max_length=200)]
Grader = Literal["local", "deepseek", "zhipu", "skipped"]


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Grade(Entry):
    score: Score
    mode: Grader
    dims: list[Score] = Field(min_length=3, max_length=3)
    hits: list[Label] = Field(max_length=40)
    missing: list[Label] = Field(max_length=40)
    summary: Text
    suggestion: Text
    issue: Text | None = None


class Round(Entry):
    prompt: Text
    answer: Text
    mode: Grader
    issue: Text | None = None


class Answer(Entry):
    qid: int
    answer: Text
    supplement: Text
    follow_up: Text
    follow_mode: Grader | None = None
    follow_skipped: bool | None = None
    skipped: bool
    seconds: int = Field(ge=0, le=345600)
    rounds: list[Round] = Field(default_factory=list, max_length=2)
    initial_missing: list[Label] | None = Field(default=None, max_length=40)
    follow_issue: Text | None = None
    feedback: Grade


class Attempt(Entry):
    at: Timestamp
    detail: Answer


class Step(Entry):
    id: int
    reason: Label


class SavedRun(Entry):
    config: Setup
    plan: list[Step] = Field(min_length=1, max_length=20)
    started: Timestamp
    updated: Timestamp
    closed: Timestamp | None
    answers: list[Attempt] = Field(max_length=20)
    pending: Answer | None

    @model_validator(mode="after")
    def check_progress(self):
        ids = [step.id for step in self.plan]
        cursor = len(self.answers)
        if (
            len(set(ids)) != len(ids)
            or self.config.count != len(ids)
            or cursor > len(ids)
            or self.config.role not in ROLES + ["全部"]
            or self.config.qids
            or any(term not in VOCAB for term in self.config.skills + self.config.job_skills)
            or (self.closed and not cursor)
            or (not self.closed and cursor >= len(ids))
            or any(a.detail.qid != ids[i] for i, a in enumerate(self.answers))
        ):
            raise ValueError("invalid session")
        if self.pending and (
            self.closed
            or not self.config.follow
            or self.pending.skipped
            or len(self.pending.rounds) >= self.config.follow_depth
            or self.pending.supplement
            or not self.pending.follow_up
            or self.pending.qid != ids[cursor]
        ):
            raise ValueError("invalid follow-up")
        return self


class Bookmark(Entry):
    qid: int
    favorite: bool
    note: str = Field(max_length=2000)
    review: bool
    marked_at: Timestamp | None


class OldResult(Entry):
    qid: int
    at: Timestamp
    score: Score
    dims: list[float] = Field(min_length=3, max_length=3)
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class Backup(Entry):
    format: Literal["interview-island/2"]
    exported: Timestamp
    role: str
    goal: int = Field(ge=1, le=50)
    questions: dict[str, Text]
    runs: list[SavedRun]
    marks: list[Bookmark]
    legacy: list[OldResult]

    @model_validator(mode="after")
    def check_bank(self):
        used = {q.qid for q in [*self.marks, *self.legacy]}
        used.update(step.id for run in self.runs for step in run.plan)
        if self.role not in ROLES or any(
            qid not in BANK or self.questions.get(str(qid)) != BANK[qid]["question"] for qid in used
        ):
            raise ValueError("bank mismatch")
        if len(self.marks) != len({m.qid for m in self.marks}) or len(self.legacy) != len(
            {m.fingerprint for m in self.legacy}
        ):
            raise ValueError("duplicates")
        if any(not 0 <= v <= 100 for entry in self.legacy for v in entry.dims):
            raise ValueError("invalid legacy result")
        return self


def export_backup(db, uid):
    role, goal = db.execute("SELECT role,goal FROM users WHERE id=?", (uid,)).fetchone()
    memory = get_memory(db, uid)
    marks = [
        {
            "qid": m["qid"],
            "favorite": bool(m["favorite"]),
            "note": m["note"],
            "review": bool(m["review"]),
            "marked_at": m["marked_at"],
        }
        for m in memory.values()
    ]
    legacy = [
        {"qid": qid, "at": at, "score": score, "dims": json.loads(dims), "fingerprint": signature}
        for qid, at, score, dims, signature in db.execute(
            "SELECT qid,at,score,dims,legacy_id FROM attempts WHERE user_id=? AND legacy_id IS NOT NULL ORDER BY id",
            (uid,),
        )
    ]
    used = set(memory)
    runs = []
    for (rid,) in db.execute("SELECT id FROM runs WHERE user_id=? ORDER BY rowid", (uid,)):
        run = get_run(db, uid, rid)
        used.update(item["id"] for item in run["plan"])
        entry = {k: run[k] for k in ("config", "plan", "started", "updated", "closed", "pending")}
        entry["answers"] = [
            {"at": at, "detail": json.loads(detail)}
            for at, detail in db.execute(
                "SELECT at,detail FROM attempts WHERE run_id=? AND user_id=? ORDER BY pos", (rid, uid)
            )
        ]
        runs.append(entry)
    return {
        "format": FORMAT,
        "exported": now(),
        "role": role,
        "goal": goal,
        "marks": marks,
        "runs": runs,
        "legacy": legacy,
        "questions": {str(i): BANK[i]["question"] for i in sorted(used)},
    }


def parse_backup(raw):
    if len(raw) > MAX_BACKUP:
        raise HTTPException(413, "请使用不超过 32 MB 的面试岛备份文件。")
    try:
        return Backup.model_validate_json(raw)
    except (ValidationError, ValueError):
        raise HTTPException(400, "备份内容不完整，或与当前题库的版本不一致。原数据没有修改。") from None


def restore_backup(db, uid, backup):
    """只允许向空档案写入。整份备份一次提交，任何错误都会让本次操作回滚。"""
    if db.execute("SELECT 1 FROM runs WHERE user_id=? LIMIT 1", (uid,)).fetchone() or any(
        m["attempts"] or m["note"] or m["favorite"] or m["review"] for m in get_memory(db, uid).values()
    ):
        raise HTTPException(409, "当前档案已有数据。请用空白访客或新账号恢复，避免覆盖已有记录。")
    db.execute("UPDATE users SET role=?,goal=? WHERE id=?", (backup.role, backup.goal, uid))
    changed = set()
    for m in backup.marks:
        changed.add(m.qid)
        db.execute(
            """INSERT OR REPLACE INTO memory(user_id,qid,favorite,note,review,marked_at)
                    VALUES(?,?,?,?,?,?)""",
            (uid, m.qid, m.favorite, m.note, m.review, m.marked_at),
        )
    for row in backup.legacy:
        changed.add(row.qid)
        db.execute(
            """INSERT INTO attempts(user_id,qid,score,mode,dims,at,detail,legacy_id)
                    VALUES(?,?,?,'legacy',?,?,'{}',?)""",
            (uid, row.qid, row.score, dump(row.dims), row.at, row.fingerprint),
        )
    for run in backup.runs:
        rid = secrets.token_hex(12)
        conf = run.config.model_dump(exclude={"qids"})
        if not run.closed:
            # 在另一台电脑恢复后，继续练习不自动调用任何付费模型。
            conf["mode"] = "local"
        pending = dump(run.pending.model_dump(exclude_none=True)) if run.pending else None
        db.execute(
            """INSERT INTO runs(id,user_id,config,plan,pending,cursor,started,updated,closed)
                    VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                rid,
                uid,
                dump(conf),
                dump([s.model_dump() for s in run.plan]),
                pending,
                len(run.answers),
                run.started,
                run.updated,
                run.closed,
            ),
        )
        for i, entry in enumerate(run.answers):
            a = entry.detail
            changed.add(a.qid)
            db.execute(
                """INSERT INTO attempts(user_id,run_id,pos,qid,score,mode,dims,at,seconds,detail)
                        VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (
                    uid,
                    rid,
                    i,
                    a.qid,
                    a.feedback.score,
                    a.feedback.mode,
                    dump(a.feedback.dims),
                    entry.at,
                    a.seconds,
                    dump(a.model_dump(exclude_none=True)),
                ),
            )
    for qid in changed:
        rebuild_memory(db, uid, qid)
