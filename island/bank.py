"""题库、简历关键词匹配、面试组卷和复习间隔。所有决策都能在界面中解释。"""

import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DAY = 86400

# 仅使用明示的技能和职业词，不依据学校、姓名、性别、年龄等背景选题。
ROLE_NAMES = {
    "前端": "前端|frontend|front-end|web开发",
    "后端": "后端|后台开发|backend|服务端",
    "Agent": "agent|智能体|大模型应用|ai应用|LLM",
    "数据分析": "数据分析|数据运营|商业分析|bi分析",
    "Java 开发": "java|springboot|mybatis",
    "Python 开发": "python|django|flask|fastapi",
    "机器学习算法": "机器学习|深度学习|算法工程师|机器学习算法|模型训练",
    "产品经理": "产品经理|产品实习|产品助理|产品设计|产品策划",
    "用户运营": "用户运营|增长运营|社群运营|活动运营|内容运营",
    "软件测试": "测试开发|软件测试|功能测试|qa|测试工程师",
    "数据库开发": "数据库开发|数据库管理|dba",
    "云计算运维": "运维|sre|devops|云计算",
    "Go 开发": "golang|go",
    "Android 开发": "android|安卓",
    "C++ 开发": "C++|cpp",
    "大数据开发": "大数据|hadoop|spark|hive|flink",
    "嵌入式开发": "嵌入式|单片机|嵌入式软件|stm32|freertos|mcu",
    "iOS 开发": "ios|swift|objective-c|uikit",
    "AI 产品经理": "ai产品|ai 产品|大模型产品|智能体产品|aigc产品",
    "C# 开发": "c#|csharp|.net|dotnet|asp.net|ef core|linq",
    "PHP 开发": "php|php-fpm|laravel|thinkphp|swoole|composer",
    "通用": "通用面试|行为面试",
}
VOCAB = {
    "SQL": "sql|mysql|postgresql|hive|数据库查询",
    "MySQL": "mysql|innodb",
    "Python": "python|pandas|sklearn",
    "Java": "java|jvm",
    "JVM": "jvm|虚拟机",
    "JavaScript": "javascript|js|es6",
    "TypeScript": "typescript|ts",
    "Vue": "vue|vue2|vue3",
    "React": "react|reactjs",
    "CSS": "css|flexbox|flex|响应式",
    "HTML": "html|html5|dom",
    "HTTP": "http|https|restful",
    "TCP": "tcp|udp|网络协议",
    "浏览器": "浏览器|渲染|跨域",
    "接口": "接口|api",
    "并发": "并发|多线程|线程池|goroutine",
    "Redis": "redis",
    "缓存": "缓存|cache",
    "消息队列": "消息队列|kafka|rabbitmq",
    "索引": "索引|b+树",
    "事务": "事务|隔离级别|mvcc",
    "Go": "golang|go|goroutine",
    "Android": "android|安卓",
    "C++": "c++|cpp|stl",
    "Docker": "docker|容器",
    "Kubernetes": "k8s|kubernetes|pod",
    "Linux": "linux|shell",
    "测试": "测试|测试用例|黑盒|自动化测试",
    "Hadoop": "hdfs|hadoop|mapreduce",
    "Spark": "spark|rdd",
    "Hive": "hive",
    "RAG": "rag|检索增强|知识库",
    "向量": "向量|embedding|召回|检索",
    "提示词": "提示词|prompt|提示工程",
    "智能体": "智能体|agent|工具调用|function calling",
    "大模型": "大模型|llm|gpt|deepseek|glm",
    "模型训练": "正则化|模型训练|梯度|过拟合",
    "分类": "逻辑回归|分类|决策树|svm",
    "模型评估": "交叉验证|auc|准确率|召回率|f1",
    "统计": "统计|显著|假设检验|置信区间|概率",
    "A/B 测试": "ab测试|a/b|ab实验|分流",
    "指标": "指标|归因|看板|数据分析|漏斗",
    "需求": "需求|用户调研|用户访谈|原型|prd",
    "产品": "产品|竞品|迭代|版本规划",
    "项目管理": "项目管理|延期|跨部门|优先级",
    "用户增长": "增长|获客|拉新|用户分层",
    "留存": "留存|活跃|召回用户|生命周期",
    "项目经验": "项目经历|项目经验|实习经历|项目复盘",
    "Spring": "spring|springboot|spring框架|springmvc|spring boot",
    "异步": "异步|promise|async|await|asyncio|协程|事件循环",
    "算法": "算法|算法设计|数据结构|复杂度",
    "事件": "事件|事件处理|浏览器事件",
    "集合": "集合框架|arraylist|hashmap|set|hashset|treemap|链表|哈希表|集合类",
    "评测": "评测|评估集|测试集|评测集|效果评估",
    "工具调用": "工具调用|tool calling|function calling|mcp",
    "智能体记忆": "智能体记忆|记忆系统|长期记忆|短期记忆|上下文管理",
    "BI": "tableau|power bi|数据可视化|bi|报表|看板",
    "数据仓库": "数仓|数据仓库|数据建模|维度建模|ETL",
    "用户研究": "用户研究|用研|用户调研|用户访谈|竞品分析|用户反馈",
    "内容运营": "内容运营|选题|内容策划|创作者|粉丝|发文",
    "活动运营": "活动运营|活动策划|活动复盘|运营活动",
    "行为面试": "行为面试|结构化面试|宝洁八大问|职业规划|团队合作|团队协作|自我介绍",
    "RTOS": "rtos|freertos|实时操作系统",
    "单片机": "单片机|stm32|mcu",
    "Swift": "swift|swiftui",
    "Objective-C": "objective-c|oc|objc",
    "UIKit": "uikit|uitableview|viewcontroller",
    "内存管理": "内存管理|内存泄漏|内存泄露|arc",
    "串行通信": "spi|uart|i2c|串口|串行通信|usart",
    "中断": "中断|isr|nvic",
    "DMA": "dma|直接存储器访问",
    "STM32": "stm32|cortex-m3",
    "商业化": "商业化|付费|变现|毛利|roi",
    "用户体验": "用户体验|交互设计|可用性",
    "知识库": "知识库|企业知识管理",
    "AI 评测": "模型评测|评测集|人工标注|幻觉",
    "JDK": "jdk|jre",
    "垃圾回收": "垃圾回收|gc|垃圾收集|内存回收",
    "Python Web": "django|flask|fastapi|wsgi|asgi",
    "Pandas": "pandas|dataframe|series",
    "微服务": "微服务|服务发现|服务治理",
    "Kafka": "kafka",
    "数据清洗": "数据清洗|缺失值|异常值|数据预处理",
    "CSS 布局": "flex|浮动|grid|布局|盒模型",
    "React Hooks": "hooks|usestate|useeffect",
    "性能优化": "性能优化|首屏|渲染性能|卡顿|掉帧|性能调优",
    "ASP.NET Core": "asp.net|aspnet|asp dotnet",
    "LINQ": "linq|selectmany",
    "EF Core": "ef core|entity framework|asnotracking",
    "PHP-FPM": "php-fpm|fastcgi",
    "PHP 框架": "laravel|thinkphp|swoole",
    "Composer": "composer|自动加载",
}

# 方向本身也是关键词，避免只写了“前端工程师”时没有任何题目匹配。
ROLE_SKILL = {
    "Agent": "智能体",
    "通用": "行为面试",
    "机器学习算法": "机器学习",
    "AI 产品经理": "AI 产品",
    "软件测试": "软件测试",
    "云计算运维": "运维",
    "大数据开发": "大数据",
    "用户运营": "用户运营",
    "嵌入式开发": "嵌入式",
}
for _role, _terms in ROLE_NAMES.items():
    _name = ROLE_SKILL.setdefault(_role, _role.removesuffix(" 开发"))
    VOCAB.setdefault(_name, _terms)


def normalize(text):
    return unicodedata.normalize("NFKC", text).casefold()


@lru_cache(maxsize=8192)
def token_pattern(word):
    # 仅缓存公开词表的表达式，不缓存任何简历或作答文本。
    needle = normalize(word)
    left = r"(?<![a-z0-9_])" if re.match(r"[a-z0-9]", needle) else ""
    right = r"(?![a-z0-9_])" if re.search(r"[a-z0-9]$", needle) else ""
    return re.compile(left + re.escape(needle) + right)


def has_token(text, word):
    return token_pattern(word).search(text) is not None


def extract_terms(text, vocabulary=VOCAB):
    text = normalize(text)
    return [
        name
        for name, synonyms in vocabulary.items()
        if any(has_token(text, s) for s in synonyms.split("|"))
    ]


def valid_source(source):
    if not isinstance(source, dict) or not all(
        isinstance(source.get(k), str) and source[k].strip() for k in ("title", "section", "url")
    ):
        return False
    url = source["url"]
    if not re.fullmatch(r"https://[^\s<>]+", url) or len(url) > 600:
        return False
    try:
        value = urlsplit(url)
        return bool(
            value.hostname and "." in value.hostname and not value.username and not value.password
        )
    except ValueError:
        return False


def load_bank(path=ROOT / "questions.json"):
    items = json.loads(path.read_text("utf-8"))["questions"]
    bank = {}
    titles = set()
    for q in items:
        title = re.sub(r"\W", "", normalize(q["question"]))
        if (
            q["id"] in bank
            or q["direction"] not in ROLE_NAMES
            or not q["concepts"]
            or title in titles
            or not title
            or not q["topic"]
            or not q["reference"].strip()
            or q["level"] not in (1, 2, 3)
            or any(not s.strip() for c in q["concepts"] for s in c.split("|"))
        ):
            raise ValueError(f"检查题目 {q['id']} 的编号、方向和评分要点")
        if "source" in q and not valid_source(q["source"]):
            raise ValueError(f"题目 {q['id']} 的来源链接格式不正确")
        titles.add(title)
        text = " ".join([q["topic"], q["question"], q["reference"]])
        q["tags"] = sorted(set(extract_terms(text)) | {ROLE_SKILL[q["direction"]]})
        bank[q["id"]] = q
    return bank


BANK = load_bank()
ROLES = [role for role in ROLE_NAMES if any(q["direction"] == role for q in BANK.values())]


def analyze(resume, jd):
    """只返回词表中的词和题号，不把简历或岗位原文写入数据库。"""
    found = set(extract_terms(resume))
    target = set(extract_terms(jd))
    in_resume = set(extract_terms(resume, ROLE_NAMES))
    in_jd = set(extract_terms(jd, ROLE_NAMES))
    found.update(ROLE_SKILL[role] for role in in_resume)
    target.update(ROLE_SKILL[role] for role in in_jd)
    scores = Counter()
    for role in ROLES:
        pool = [q for q in BANK.values() if q["direction"] == role and not q.get("case")]
        matches = sum(len(set(q["tags"]) & found) + 2 * len(set(q["tags"]) & target) for q in pool)
        scores[role] = (
            12 * (role in in_jd)
            + 4 * (role in in_resume)
            + 6 * (role == "AI 产品经理" and role in in_jd)
            + matches / max(len(pool), 1) * 2
        )
    # 偶然出现在一道题里的词（如“测试前端页面”）不足以推荐整个方向。
    threshold = max(scores.values(), default=0) * 0.14

    def terms(values, explicit):
        named = {ROLE_SKILL[role] for role in explicit}
        return sorted(values, key=lambda term: (term not in named, term))[:70]

    return {
        "resume": terms(found, in_resume),
        "jd": terms(target, in_jd),
        "roles": [role for role, score in scores.most_common() if score > 0 and score >= threshold][:4],
    }


def schedule(previous, score, now):
    """按最近一次完整作答更新。低分当天回练，连续答好后逐步拉长复习间隔。"""
    if score < 70:
        return {"streak": 0, "gap": 0, "due": now, "review": 1}
    old = previous or {}
    if old.get("streak") and (old.get("due") or 0) > now and score >= 80:
        # 同一天反复刷一道题，不提前跳过记忆周期。
        return {k: old[k] for k in ("streak", "gap", "due", "review")}
    streak = old.get("streak", 0) + 1
    gap = (1, 3, 7, 14, 30, 60)[min(5, streak - 1)]
    if score < 80:
        gap = 1
        streak = 1
    return {"streak": streak, "gap": gap, "due": now + gap * DAY, "review": 0}


def select_plan(pool, memory, count, now, seed, skills=(), job_skills=(), progressive=False):
    """融合岗位技能、到期程度、薄弱点和新题；贪心选择时降低相同知识点的权重。"""
    skills, job_skills = set(skills), set(job_skills)
    ranked = []
    # 同一岗位内，所有题都有的词只能说明方向，不能盖过具体要求。
    freq = Counter(t for q in pool for t in q["tags"])

    def by_specificity(t):
        return freq[t], t

    for q in pool:
        m = memory.get(q["id"], {})
        due = m.get("due")
        tries = m.get("attempts", 0)
        behind = max(0, (now - due) / DAY) if due else 0
        tags = set(q["tags"])
        shared, job = (
            sorted(tags & skills, key=by_specificity),
            sorted(tags & job_skills, key=by_specificity),
        )
        tie = int(hashlib.sha256(f"{seed}/{q['id']}".encode()).hexdigest()[:8], 16) / 2**32

        def weight(terms):
            return sum(1 - freq[t] / len(pool) * 0.7 for t in terms[:3])

        points = tie * 2 + weight(shared) * 5 + weight(job) * 9
        priority = (
            2 if job and freq[job[0]] < len(pool) else 1 if shared and freq[shared[0]] < len(pool) else 0
        )
        if m.get("review"):
            points += 5
        if not tries:
            points += 3
            why = "还没练过"
        elif due and due <= now:
            points += 4 + min(4, math.log2(1 + behind)) + (100 - m["last_score"]) / 20
            why = "上次需要加强" if m["last_score"] < 70 else "到期复习"
        else:
            points -= 4
            why = "巩固练习"
        if m.get("review"):
            why = "重点复习"
        if job or shared:
            use_job = job and (priority != 1 or not shared)
            why = ("岗位要求 · " if use_job else "简历相关 · ") + " / ".join(
                (job if use_job else shared)[:2]
            )
        ranked.append((priority, points, q, why))

    plan, topics, roles = [], Counter(), Counter()
    while ranked and len(plan) < count:
        target = 1 + (len(plan) * 2 / max(1, count - 1)) if progressive else 1.5

        def rank(item, target=target):
            priority, value, q, _ = item
            return (
                priority,
                value
                - topics[q["topic"]] * 2.6
                - roles[q["direction"]] * 1.8
                - abs(q["level"] - target) * (1.4 if progressive else 0.5),
            )

        best = max(ranked, key=rank)
        ranked.remove(best)
        _, _, q, reason = best
        topics[q["topic"]] += 1
        roles[q["direction"]] += 1
        plan.append({"id": q["id"], "reason": reason})
    return plan
