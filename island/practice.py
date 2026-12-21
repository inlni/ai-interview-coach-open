"""面试流程。初答、追问、补充和写入复习计划构成一次作答。"""

import secrets
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from island.bank import BANK, ROLES, VOCAB, select_plan
from island.store import connect, dump, get_memory, get_run, now, public_run, remember, user_id
from scoring import evaluate, server_options


class Setup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["interview", "practice", "review", "targeted"] = "interview"
    role: str = "前端"
    count: int = Field(default=5, ge=1, le=20)
    level: int = Field(default=0, ge=0, le=3)
    sourced: bool = False
    follow: bool = True
    follow_depth: int = Field(default=1, ge=1, le=3)
    instant: bool = False
    mode: Literal["local", "server", "deepseek", "zhipu"] = "local"
    qids: list[int] = Field(default_factory=list, max_length=20)
    skills: list[str] = Field(default_factory=list, max_length=70)
    job_skills: list[str] = Field(default_factory=list, max_length=70)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pos: int = Field(ge=0, le=20)
    stage: Literal["answer", "follow"] = "answer"
    round_index: int = Field(default=0, ge=0, le=2)
    answer: str = Field(default="", max_length=5000)
    seconds: int = Field(default=0, ge=0, le=86400)
    skip: bool = False
    key: SecretStr = Field(default=SecretStr(""), max_length=512)
    local_only: bool = False


def create_run(db, uid, setup):
    if setup.role not in ROLES + ["全部"]:
        raise HTTPException(400, "这个岗位不存在，请重新选择。")
    if setup.mode == "server" and not server_options():
        raise HTTPException(400, "没有配置站点模型，请使用本地模式或自己的密钥。")
    rid = secrets.token_hex(12)
    conf = setup.model_dump(exclude={"qids"})
    # 不能把调用方的任意简历文本写进计划。
    for field in ("skills", "job_skills"):
        conf[field] = [s for s in dict.fromkeys(conf[field]) if s in VOCAB]
    if setup.qids:
        if setup.kind not in ("practice", "review") or not all(qid in BANK for qid in setup.qids):
            raise HTTPException(400, "题目列表有变化，请重新选择。")
        plan = [
            {"id": qid, "reason": "指定练习" if setup.kind == "practice" else "复习计划"}
            for qid in dict.fromkeys(setup.qids)
        ]
        if len({BANK[step["id"]]["direction"] for step in plan}) == 1:
            conf["role"] = BANK[plan[0]["id"]]["direction"]
        else:
            conf["role"] = "全部"
    else:
        pool = [
            q
            for q in BANK.values()
            if not q.get("case")
            and setup.role in ("全部", q["direction"])
            and setup.level in (0, q["level"])
            and (not setup.sourced or q.get("source"))
        ]
        if not pool:
            raise HTTPException(400, "当前筛选条件下没有题目，换一个难度或方向试试。")
        plan = select_plan(
            pool,
            get_memory(db, uid),
            setup.count,
            now(),
            rid,
            conf["skills"],
            conf["job_skills"],
            progressive=True,
        )
    conf["count"] = len(plan)
    if setup.kind in ("review", "practice"):
        conf.update(instant=True, follow=False)
    tick = now()
    db.execute(
        "INSERT INTO runs(id,user_id,config,plan,started,updated) VALUES(?,?,?,?,?,?)",
        (rid, uid, dump(conf), dump(plan), tick, tick),
    )
    return public_run(db, uid, rid)


def save_answer(db, run, detail):
    """只在本题结束时写入，补答不会把一道题累计两次。"""
    grade = detail["feedback"]
    tick, uid, qid, pos = now(), run["user_id"], detail["qid"], run["cursor"]
    db.execute(
        """INSERT INTO attempts(user_id,run_id,pos,qid,score,mode,dims,at,seconds,detail)
                  VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (
            uid,
            run["id"],
            pos,
            qid,
            grade["score"],
            grade["mode"],
            dump(grade["dims"]),
            tick,
            detail["seconds"],
            dump(detail),
        ),
    )
    remember(db, uid, qid, grade["score"], tick)
    if pos + 1 < len(run["plan"]) and run["config"]["kind"] in ("interview", "targeted"):
        # 根据最终回答调整下一题的顺序，不改变用户指定的题目集合。
        target = BANK[qid]["level"]
        if not run["config"]["level"]:
            target += 1 if grade["score"] >= 85 else -1 if grade["score"] < 55 else 0
            target = max(1, min(3, target))
        choices = run["plan"][pos + 1 :]

        # 定制面试保留岗位要求优先、简历匹配其次、同岗补题在后的顺序。
        def priority(step):
            if run["config"]["kind"] != "targeted":
                return 0
            return (
                0
                if step["reason"].startswith("岗位要求")
                else 1
                if step["reason"].startswith("简历相关")
                else 2
            )

        pick = min(
            range(len(choices)),
            key=lambda i: (
                priority(choices[i]),
                abs(BANK[choices[i]["id"]]["level"] - target) * 2
                + (BANK[choices[i]["id"]]["topic"] == BANK[qid]["topic"])
                + i * 0.4,
            ),
        )
        if pick:
            run["plan"].insert(pos + 1, run["plan"].pop(pos + 1 + pick))
    db.execute(
        "UPDATE runs SET cursor=?,pending=NULL,updated=?,closed=?,plan=? WHERE id=?",
        (pos + 1, tick, tick if pos + 1 == len(run["plan"]) else None, dump(run["plan"]), run["id"]),
    )


def ensure_step(run, sub):
    previous = (run["pending"] or {}).get("rounds", [])
    if (
        run["closed"]
        or sub.pos != run["cursor"]
        or bool(run["pending"]) != (sub.stage == "follow")
        or len(previous) != sub.round_index
    ):
        raise HTTPException(409, "该题已经提交或练习已结束，正在同步最新进度。")


def submit(path, request, rid, sub):
    value = sub.answer.strip()
    if not value and not sub.skip:
        raise HTTPException(400, "请写下回答后再提交，或选择跳过。")
    with connect(path) as db:
        uid = user_id(db, request)
        run = get_run(db, uid, rid)
        ensure_step(run, sub)

    pos, conf = run["cursor"], run["config"]
    qid = run["plan"][pos]["id"]
    question = BANK[qid]
    prev = run["pending"]
    detail = prev or {
        "qid": qid,
        "answer": value if not sub.skip else "",
        "follow_up": "",
        "supplement": "",
        "seconds": 0,
        "skipped": sub.skip,
    }
    detail["seconds"] += sub.seconds
    previous = detail.get("rounds", [])
    answered = len(previous) + int(bool(prev))
    should_ask = conf["follow"] and not sub.skip and answered < conf.get("follow_depth", 1)
    if prev and sub.skip:
        detail["follow_skipped"] = True
    elif sub.skip:
        detail["feedback"] = {
            "score": 0,
            "dims": [0, 0, 0],
            "mode": "skipped",
            "hits": [],
            "missing": [s.split("|")[0] for s in question["concepts"]],
            "summary": "本题已跳过，按 0 分计入本轮。",
            "suggestion": "先对照参考要点理解题意，再从复习计划重新练习。",
        }
    else:
        if prev:
            detail["supplement"] = value
        feedback = evaluate(
            question,
            detail["answer"],
            detail["follow_up"],
            detail["supplement"],
            ask=should_ask,
            mode="local" if sub.local_only else conf["mode"],
            key=sub.key.get_secret_value(),
            previous=previous,
        )
        if should_ask:
            if prev:
                detail["rounds"] = [
                    *previous,
                    {
                        "prompt": detail["follow_up"],
                        "answer": value,
                        "mode": detail.get("follow_mode") or "local",
                        **({"issue": detail["follow_issue"]} if detail.get("follow_issue") else {}),
                    },
                ]
                detail["supplement"] = ""
            else:
                detail["initial_missing"] = feedback["missing"]
            detail["follow_up"] = feedback.pop("ask")
            detail["follow_mode"] = feedback.pop("ask_mode", feedback["mode"])
            if feedback.get("issue"):
                detail["follow_issue"] = feedback["issue"]
            else:
                detail.pop("follow_issue", None)
        detail["feedback"] = feedback

    # 网络评分期间不占写锁。返回时校验当前步骤，拒绝重复提交和已退出的账号。
    with connect(path, write=True) as db:
        current = get_run(db, user_id(db, request), rid)
        ensure_step(current, sub)
        # 在线失败或用户主动切换后，本场后续补答、下一题及重新打开时都不再外发。
        if conf["mode"] != "local" and (sub.local_only or detail["feedback"].get("issue")):
            current["config"]["mode"] = "local"
            db.execute("UPDATE runs SET config=? WHERE id=?", (dump(current["config"]), rid))
        if should_ask:
            db.execute("UPDATE runs SET pending=?,updated=? WHERE id=?", (dump(detail), now(), rid))
        else:
            save_answer(db, current, detail)
        return public_run(db, uid, rid)


def finish(db, uid, rid):
    run = get_run(db, uid, rid)
    if run["closed"]:
        return public_run(db, uid, rid)
    if run["pending"]:
        detail = run["pending"]
        detail["follow_skipped"] = True
        save_answer(db, run, detail)
    elif not run["cursor"]:
        raise HTTPException(400, "请先答一道题，或暂存本次练习。")
    db.execute("UPDATE runs SET closed=?,updated=? WHERE id=?", (now(), now(), rid))
    return public_run(db, uid, rid)
