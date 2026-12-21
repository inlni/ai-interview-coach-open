"""前后端同源接口。静态目录限定在 web/dist，数据库和配置保留在其外。"""

import os
import sqlite3
import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from island import database_path, installation_id
from island.backup import MAX_BACKUP, export_backup, parse_backup, restore_backup
from island.bank import BANK, DAY, ROLES, ROOT, analyze, select_plan
from island.imports import MAX_BYTES, MAX_CHARS, extract_document, read_legacy
from island.practice import Setup, Submission, create_run, finish, submit
from island.store import (
    COOKIE,
    answer_history,
    connect,
    correct_password,
    dump,
    ensure_guest,
    get_memory,
    get_run,
    initialize,
    new_token,
    now,
    password_hash,
    public_run,
    rebuild_memory,
    summary,
    user_id,
)
from scoring import PROVIDERS, server_options


class Credentials(BaseModel):
    handle: str = Field(min_length=3, max_length=24, pattern=r"^[a-zA-Z0-9_\-\u4e00-\u9fff]+$")
    password: SecretStr = Field(min_length=8, max_length=128)
    migrate: bool = False


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    role: str
    goal: int = Field(ge=1, le=50)


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    favorite: bool | None = None
    review: bool | None = None
    note: str | None = Field(default=None, max_length=2000)


class Match(BaseModel):
    resume: str = Field(default="", max_length=MAX_CHARS)
    jd: str = Field(default="", max_length=MAX_CHARS)


class Limiter:
    """单机限流，并发提交同一题时只发出一次模型请求。"""

    def __init__(self):
        self.hits = defaultdict(deque)
        self.active = set()
        self.lock = threading.Lock()

    def check(self, key, maximum):
        with self.lock:
            queue = self.hits[key]
            t = time.monotonic()
            while queue and queue[0] <= t - 60:
                queue.popleft()
            if len(queue) >= maximum:
                raise HTTPException(429, "操作太频繁，请稍后再试。")
            queue.append(t)

    @contextmanager
    def exclusive(self, key):
        with self.lock:
            if key in self.active:
                raise HTTPException(409, "这道题正在评分，请稍后刷新进度。")
            self.active.add(key)
        try:
            yield
        finally:
            with self.lock:
                self.active.discard(key)


def current_state(db, uid):
    state = summary(db, uid)
    tick = now()
    role = state["user"]["role"]
    pool = [q for q in BANK.values() if q["direction"] == role and not q.get("case")]
    state["picks"] = select_plan(pool, state["memory"], 8, tick, f"{uid}:{(tick + 28800) // DAY}")
    return state


def migrate_guest(db, guest, target):
    for table in ("runs", "attempts"):
        db.execute(f"UPDATE {table} SET user_id=? WHERE user_id=?", (target, guest))
    marks = get_memory(db, guest)
    saved = get_memory(db, target)
    for qid, m in marks.items():
        old = saved.get(qid, {})
        notes = dict.fromkeys(n for n in (old.get("note"), m["note"]) if n)
        note = "\n\n".join(notes)
        if len(note) > 2000:
            raise HTTPException(
                409, f"第 {qid} 题的两份笔记合并后超过 2000 字，请先导出备用并缩短笔记。"
            )
        last = max((m, old), key=lambda entry: entry.get("marked_at") or 0)
        db.execute(
            """INSERT INTO memory(user_id,qid,favorite,review,note,marked_at) VALUES(?,?,?,?,?,?)
          ON CONFLICT(user_id,qid) DO UPDATE SET favorite=MAX(memory.favorite,excluded.favorite),
          note=excluded.note,review=excluded.review,marked_at=excluded.marked_at""",
            (target, qid, m["favorite"], last["review"], note, last["marked_at"]),
        )
        rebuild_memory(db, target, qid)
    db.execute("DELETE FROM users WHERE id=? AND handle IS NULL", (guest,))


def create_app(path=None, *, static=True):
    dbpath = database_path(path).resolve()
    installation = installation_id(dbpath)
    instance = initialize(dbpath)
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    # 同一主机不同端口的浏览器共享 Cookie，开发版不能让正式版访客意外掉线。
    api.state.cookie = COOKIE + "_" + instance
    limiter = Limiter()

    @api.middleware("http")
    async def same_site(request, call_next):
        if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD"):
            origin = request.headers.get("origin")
            if request.headers.get("x-interview-island") != "1" or (
                origin and urlsplit(origin).netloc != request.headers.get("host")
            ):
                return JSONResponse({"detail": "请从面试岛页面发起操作。"}, 403)
            size = request.headers.get("content-length", "")
            if request.method == "DELETE" and not size and "transfer-encoding" not in request.headers:
                size = "0"
            limit = MAX_BACKUP if request.url.path == "/api/restore" else MAX_BYTES
            if not size.isascii() or not size.isdigit() or len(size) > 10 or int(size) > limit + 65536:
                return JSONResponse(
                    {"detail": f"请求过大，请使用 {limit // (1024 * 1024)} MB 以内的文件。"}, 413
                )
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        return response

    hosts = ["localhost", "127.0.0.1", "[::1]", "testserver"]
    hosts.extend(h.strip() for h in os.getenv("INTERVIEW_HOSTS", "").split(",") if h.strip())
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @api.exception_handler(RequestValidationError)
    async def invalid(_request, _exc):
        # 不在错误响应中回显任何表单原文、密钥或密码。
        return JSONResponse({"detail": "输入格式或长度不符合要求，请检查后再试。"}, 422)

    @api.get("/api/health")
    def health():
        return {"app": "interview-island", "version": 2, "installation": installation}

    @api.get("/api/boot")
    def boot(request: Request, response: Response):
        with connect(dbpath, write=True) as db:
            uid = ensure_guest(db, request, response)
        options = server_options()
        with connect(dbpath) as db:
            return {
                **current_state(db, uid),
                "roles": ROLES,
                "questions": list(BANK.values()),
                "provider": PROVIDERS[options[0]][2] if options else None,
            }

    @api.get("/api/state")
    def state(request: Request):
        with connect(dbpath) as db:
            return current_state(db, user_id(db, request))

    @api.post("/api/register")
    def register(body: Credentials, request: Request, response: Response):
        limiter.check(("auth", request.client.host), 15)
        hashed = password_hash(body.password.get_secret_value())
        with connect(dbpath, write=True) as db:
            uid = user_id(db, request)
            try:
                updated = db.execute(
                    "UPDATE users SET handle=?,password=?,name=? WHERE id=? AND handle IS NULL",
                    (body.handle.casefold(), hashed, body.handle, uid),
                ).rowcount
            except sqlite3.IntegrityError:
                raise HTTPException(409, "这个用户名已有同学在用，请换一个。") from None
            if not updated:
                raise HTTPException(409, "已经登录，若要注册新账号，请先退出。")
            new_token(db, uid, request, response)
            return current_state(db, uid)

    @api.post("/api/login")
    def login(body: Credentials, request: Request, response: Response):
        limiter.check(("auth", request.client.host), 15)
        with connect(dbpath) as db:
            row = db.execute(
                "SELECT id,password FROM users WHERE handle=?", (body.handle.casefold(),)
            ).fetchone()
        if not row or not correct_password(body.password.get_secret_value(), row["password"]):
            raise HTTPException(401, "用户名或密码不正确，请核对。")
        target = row["id"]
        with connect(dbpath, write=True) as db:
            uid = user_id(db, request)
            if db.execute("SELECT handle FROM users WHERE id=?", (uid,)).fetchone()[0]:
                raise HTTPException(409, "请先退出当前账号。")
            if body.migrate:
                db.execute(
                    """DELETE FROM attempts WHERE user_id=? AND legacy_id IN (
                    SELECT legacy_id FROM attempts WHERE user_id=? AND legacy_id IS NOT NULL)""",
                    (uid, target),
                )
                migrate_guest(db, uid, target)
            new_token(db, target, request, response)
            return current_state(db, target)

    @api.post("/api/logout")
    def logout(request: Request, response: Response):
        with connect(dbpath, write=True) as db:
            uid = user_id(db, request)
            if not db.execute("SELECT handle FROM users WHERE id=?", (uid,)).fetchone()[0]:
                raise HTTPException(400, "当前为访客。")
            guest = db.execute("INSERT INTO users(created) VALUES(?)", (now(),)).lastrowid
            new_token(db, guest, request, response)
            return current_state(db, guest)

    @api.patch("/api/profile")
    def profile(body: Profile, request: Request):
        if body.role not in ROLES or not body.name.strip():
            raise HTTPException(400, "请选择方向并填写有效昵称。")
        with connect(dbpath, write=True) as db:
            uid = user_id(db, request)
            db.execute(
                "UPDATE users SET name=?,role=?,goal=? WHERE id=?",
                (body.name.strip(), body.role, body.goal, uid),
            )
            return current_state(db, uid)

    @api.patch("/api/marks/{qid}")
    def mark(qid: int, body: Change, request: Request):
        if qid not in BANK:
            raise HTTPException(404, "没有这道题。")
        with connect(dbpath, write=True) as db:
            uid = user_id(db, request)
            db.execute("INSERT OR IGNORE INTO memory(user_id,qid) VALUES(?,?)", (uid, qid))
            if body.favorite is not None:
                db.execute(
                    "UPDATE memory SET favorite=? WHERE user_id=? AND qid=?", (body.favorite, uid, qid)
                )
            if body.review is not None:
                tick = now()
                db.execute(
                    "UPDATE memory SET review=?,due=?,marked_at=? WHERE user_id=? AND qid=?",
                    (body.review, tick if body.review else None, tick, uid, qid),
                )
            if body.note is not None:
                db.execute(
                    "UPDATE memory SET note=? WHERE user_id=? AND qid=?", (body.note.strip(), uid, qid)
                )
            return get_memory(db, uid)[qid]

    @api.get("/api/questions/{qid}/history")
    def history(qid: int, request: Request):
        with connect(dbpath) as db:
            uid = user_id(db, request)
            if qid not in BANK:
                raise HTTPException(404, "没有这道题。")
            return answer_history(db, uid, qid)

    @api.post("/api/match")
    def match(body: Match, request: Request):
        with connect(dbpath) as db:
            user_id(db, request)
        return analyze(body.resume, body.jd)

    @api.post("/api/extract")
    def extract(request: Request, file: UploadFile):
        with connect(dbpath) as db:
            uid = user_id(db, request)
        limiter.check(("extract", uid), 12)
        return extract_document(file.filename or "", file.file.read(MAX_BYTES + 1))

    @api.post("/api/runs")
    def start(body: Setup, request: Request):
        with connect(dbpath, write=True) as db:
            uid = user_id(db, request)
            limiter.check(("run", uid), 40)
            return create_run(db, uid, body)

    @api.get("/api/runs/{rid}")
    def run(rid: str, request: Request):
        with connect(dbpath) as db:
            return public_run(db, user_id(db, request), rid)

    @api.post("/api/runs/{rid}/answer")
    def answer(rid: str, body: Submission, request: Request):
        with connect(dbpath) as db:
            uid = user_id(db, request)
        limiter.check(("answer", uid), 60)
        with limiter.exclusive((uid, rid)):
            return submit(dbpath, request, rid, body)

    @api.post("/api/runs/{rid}/finish")
    def finish_run(rid: str, request: Request):
        with connect(dbpath, write=True) as db:
            return finish(db, user_id(db, request), rid)

    @api.delete("/api/runs/{rid}")
    def remove(rid: str, request: Request):
        with connect(dbpath, write=True) as db:
            uid = user_id(db, request)
            get_run(db, uid, rid)
            touched = db.execute("SELECT DISTINCT qid FROM attempts WHERE run_id=?", (rid,)).fetchall()
            db.execute("DELETE FROM runs WHERE id=?", (rid,))
            for (qid,) in touched:
                rebuild_memory(db, uid, qid)
            return current_state(db, uid)

    @api.post("/api/legacy")
    def legacy(request: Request, file: UploadFile):
        with connect(dbpath) as db:
            uid = user_id(db, request)
        rows, ignored = read_legacy(file.file.read(MAX_BYTES + 1))
        inserted, changed = 0, set()
        with connect(dbpath, write=True) as db:
            user_id(db, request)
            for qid, at, scores, signature in rows:
                n = db.execute(
                    """INSERT OR IGNORE INTO attempts(user_id,qid,score,mode,dims,at,detail,legacy_id)
                    VALUES(?,?,?,'legacy',?,?,'{}',?)""",
                    (uid, qid, round(scores[0]), dump(scores[1:]), at, signature),
                ).rowcount
                if n:
                    changed.add(qid)
                    inserted += 1
            for qid in changed:
                rebuild_memory(db, uid, qid)
        return {"imported": inserted, "ignored": ignored + len(rows) - inserted}

    @api.get("/api/export")
    def export(request: Request):
        with connect(dbpath) as db:
            return export_backup(db, user_id(db, request))

    @api.post("/api/restore")
    def restore(request: Request, file: UploadFile):
        if request.headers.get("x-island-confirm") != "restore":
            raise HTTPException(400, "请选择备份并确认恢复。")
        with connect(dbpath) as db:
            uid = user_id(db, request)
        limiter.check(("restore", uid), 6)
        backup = parse_backup(file.file.read(MAX_BACKUP + 1))
        with connect(dbpath, write=True) as db:
            restore_backup(db, user_id(db, request), backup)
            return current_state(db, uid)

    @api.delete("/api/data")
    def clear(request: Request):
        if request.headers.get("x-island-confirm") != "clear":
            raise HTTPException(400, "需要确认后才能清空数据。")
        with connect(dbpath, write=True) as db:
            uid = user_id(db, request)
            for table in ("attempts", "runs", "memory"):
                db.execute(f"DELETE FROM {table} WHERE user_id=?", (uid,))
            return current_state(db, uid)

    if static:
        api.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True), name="app")
    return api
