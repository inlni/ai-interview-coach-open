"""SQLite 持久化。一个浏览器可以先以访客身份使用，注册后保留原来的记录。"""

import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException

from island.bank import DAY, schedule

COOKIE = "island_session"
LIFETIME = 90 * DAY
SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    name TEXT PRIMARY KEY, value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    handle TEXT UNIQUE, password TEXT, name TEXT NOT NULL DEFAULT '访客',
    role TEXT NOT NULL DEFAULT '前端', goal INTEGER NOT NULL DEFAULT 5,
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tokens (
    token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
    config TEXT NOT NULL, plan TEXT NOT NULL, pending TEXT, cursor INTEGER DEFAULT 0,
    started INTEGER NOT NULL, updated INTEGER NOT NULL, closed INTEGER
);
CREATE INDEX IF NOT EXISTS runs_user ON runs(user_id,updated DESC);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
    run_id TEXT REFERENCES runs ON DELETE CASCADE, pos INTEGER, qid INTEGER NOT NULL,
    score INTEGER NOT NULL, mode TEXT NOT NULL, dims TEXT NOT NULL, at INTEGER NOT NULL,
    seconds INTEGER NOT NULL DEFAULT 0, detail TEXT NOT NULL, legacy_id TEXT,
    UNIQUE(run_id,pos), UNIQUE(user_id,legacy_id)
);
CREATE INDEX IF NOT EXISTS attempts_user ON attempts(user_id,at DESC);
CREATE INDEX IF NOT EXISTS attempts_review ON attempts(user_id,qid,at);
CREATE TABLE IF NOT EXISTS memory (
    user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, qid INTEGER NOT NULL,
    favorite INTEGER NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '',
    review INTEGER NOT NULL DEFAULT 0, streak INTEGER NOT NULL DEFAULT 0,
    gap INTEGER NOT NULL DEFAULT 0, due INTEGER, last_score INTEGER, last_at INTEGER,
    attempts INTEGER NOT NULL DEFAULT 0, best INTEGER, marked_at INTEGER,
    PRIMARY KEY (user_id,qid)
);
"""


def now():
    return int(time.time())


def dump(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


@contextmanager
def connect(path, *, write=False):
    db = sqlite3.connect(path, timeout=12, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def initialize(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=12)
    try:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        # 沿用已有访客的 Cookie 名，以后移动项目目录也保留同一份档案。
        db.execute(
            "INSERT OR IGNORE INTO settings(name,value) VALUES('instance',?)",
            (digest(str(Path(path).resolve()))[:12],),
        )
        instance = db.execute("SELECT value FROM settings WHERE name='instance'").fetchone()[0]
        if "marked_at" not in {c[1] for c in db.execute("PRAGMA table_info(memory)")}:
            db.execute("ALTER TABLE memory ADD COLUMN marked_at INTEGER")
            db.execute(
                "UPDATE memory SET marked_at=COALESCE(due,?) WHERE review=1 AND attempts=0", (now(),)
            )
        db.execute("DELETE FROM tokens WHERE expires < ?", (now(),))
        db.execute(
            "DELETE FROM users WHERE handle IS NULL AND created < ? AND NOT EXISTS "
            "(SELECT 1 FROM tokens WHERE tokens.user_id=users.id)",
            (now() - LIFETIME,),
        )
        db.commit()
        return instance
    finally:
        db.close()


def password_hash(value, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(
        value.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024
    )
    return salt + "." + digest.hex()


def correct_password(value, hashed):
    return hmac.compare_digest(password_hash(value, hashed.split(".")[0]), hashed)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def new_token(db, uid, request, response):
    cookie = request.app.state.cookie
    db.execute("DELETE FROM tokens WHERE token=?", (digest(request.cookies.get(cookie, "")),))
    token = secrets.token_urlsafe(36)
    db.execute("INSERT INTO tokens VALUES(?,?,?)", (digest(token), uid, now() + LIFETIME))
    response.set_cookie(
        cookie,
        token,
        max_age=LIFETIME,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )


def user_id(db, request):
    token = digest(request.cookies.get(request.app.state.cookie, ""))
    row = db.execute("SELECT user_id FROM tokens WHERE token=? AND expires>?", (token, now())).fetchone()
    if not row:
        raise HTTPException(401, "登录已过期，请刷新后再试。")
    expected = request.headers.get("x-island-user")
    if expected and expected != str(row[0]):
        raise HTTPException(401, "当前账号已切换，请刷新后再试。")
    return row[0]


def ensure_guest(db, request, response):
    try:
        uid = user_id(db, request)
    except HTTPException:
        if request.headers.get("x-island-user"):
            raise
        uid = db.execute("INSERT INTO users(created) VALUES(?)", (now(),)).lastrowid
        new_token(db, uid, request, response)
    else:
        # 活跃访客按最近一次使用时间延长保存期。
        cookie = request.app.state.cookie
        token = request.cookies[cookie]
        row = db.execute("SELECT expires FROM tokens WHERE token=?", (digest(token),)).fetchone()
        if row[0] < now() + LIFETIME - DAY:
            db.execute("UPDATE tokens SET expires=? WHERE token=?", (now() + LIFETIME, digest(token)))
            response.set_cookie(
                cookie,
                token,
                max_age=LIFETIME,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
            )
    return uid


def get_memory(db, uid):
    return {
        row["qid"]: dict(row)
        for row in db.execute(
            "SELECT qid,favorite,review,streak,gap,due,attempts,last_score,last_at,best,note,marked_at "
            "FROM memory WHERE user_id=?",
            (uid,),
        )
    }


def remember(db, uid, qid, score, at):
    row = db.execute("SELECT * FROM memory WHERE user_id=? AND qid=?", (uid, qid)).fetchone()
    update = schedule(dict(row) if row else {}, score, at)
    db.execute(
        """INSERT INTO memory(user_id,qid,last_score,best,last_at,attempts,streak,gap,due,review)
        VALUES(?,?,?,?,?,1,?,?,?,?) ON CONFLICT(user_id,qid) DO UPDATE SET
        last_score=excluded.last_score, best=MAX(COALESCE(memory.best,0),excluded.last_score),
        last_at=excluded.last_at, attempts=memory.attempts+1, streak=excluded.streak,
        gap=excluded.gap,due=excluded.due,review=excluded.review,marked_at=NULL""",
        (uid, qid, score, score, at, update["streak"], update["gap"], update["due"], update["review"]),
    )


def rebuild_memory(db, uid, qid):
    manual = db.execute(
        "SELECT review,marked_at FROM memory WHERE user_id=? AND qid=? AND marked_at IS NOT NULL",
        (uid, qid),
    ).fetchone()
    db.execute(
        "UPDATE memory SET attempts=0,last_score=NULL,last_at=NULL,best=NULL,"
        "review=0,gap=0,streak=0,due=NULL,marked_at=NULL WHERE user_id=? AND qid=?",
        (uid, qid),
    )
    for row in db.execute(
        "SELECT score,at FROM attempts WHERE user_id=? AND qid=? ORDER BY at,id", (uid, qid)
    ):
        remember(db, uid, qid, row["score"], row["at"])
    # 删除旧场次、合并访客或补录旧成绩时，保持最后一次手动调整的意图。
    if manual:
        review, at = manual
        db.execute(
            "UPDATE memory SET review=?,marked_at=?,due=? WHERE user_id=? AND qid=? "
            "AND (last_at IS NULL OR last_at<=?)",
            (review, at, at if review else None, uid, qid, at),
        )
    db.execute(
        "DELETE FROM memory WHERE user_id=? AND qid=? AND attempts=0 AND favorite=0 AND note='' AND review=0",
        (uid, qid),
    )


def get_run(db, uid, rid):
    row = db.execute("SELECT * FROM runs WHERE id=? AND user_id=?", (rid, uid)).fetchone()
    if not row:
        raise HTTPException(404, "没有找到这场练习。")
    return {
        **dict(row),
        "config": json.loads(row["config"]),
        "plan": json.loads(row["plan"]),
        "pending": json.loads(row["pending"]) if row["pending"] else None,
    }


def answer_history(db, uid, qid):
    """只读当前档案可回看的作答，整场反馈的未结束练习不在此提前揭晓。"""
    rows = db.execute(
        """
        SELECT a.run_id,a.at,a.score,a.mode,a.seconds,a.detail,r.closed
        FROM attempts a LEFT JOIN runs r ON a.run_id=r.id AND r.user_id=a.user_id
        WHERE a.user_id=? AND a.qid=?
          AND (a.run_id IS NULL OR r.closed IS NOT NULL OR json_extract(r.config,'$.instant')=1)
        ORDER BY a.at DESC,a.id DESC LIMIT 6
        """,
        (uid, qid),
    )
    return [
        {**dict(row), "detail": json.loads(row["detail"]) if row["run_id"] else None} for row in rows
    ]


def public_run(db, uid, rid):
    run = get_run(db, uid, rid)
    run.pop("user_id")
    if run["pending"]:
        run["pending"].pop("feedback", None)
        run["pending"].pop("initial_missing", None)
    show = run["closed"] or run["config"]["instant"]
    run["answers"] = (
        [
            json.loads(r[0])
            for r in db.execute(
                "SELECT detail FROM attempts WHERE run_id=? AND user_id=? ORDER BY pos", (rid, uid)
            )
        ]
        if show
        else []
    )
    return run


def summary(db, uid):
    user = dict(
        db.execute("SELECT id,handle,name,role,goal,created FROM users WHERE id=?", (uid,)).fetchone()
    )
    runs = []
    for row in db.execute(
        """SELECT r.id,r.config,r.cursor,r.started,r.updated,r.closed,
        ROUND(AVG(a.score),1) AS score, COALESCE(SUM(a.seconds),0) AS seconds
        FROM runs r LEFT JOIN attempts a ON a.run_id=r.id WHERE r.user_id=?
        GROUP BY r.id ORDER BY r.updated DESC,r.rowid DESC""",
        (uid,),
    ):
        item = dict(row)
        item["config"] = json.loads(item["config"])
        runs.append(item)
    activity = []
    for row in db.execute(
        """SELECT run_id,qid,score,mode,dims,at,seconds FROM attempts
                             WHERE user_id=? ORDER BY at DESC,id DESC""",
        (uid,),
    ):
        activity.append({**dict(row), "dims": json.loads(row["dims"])})
    return {"user": user, "memory": get_memory(db, uid), "runs": runs, "activity": activity}
