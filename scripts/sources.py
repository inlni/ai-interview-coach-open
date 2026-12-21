"""从题库生成可回查的中文资料目录。运行 python scripts/sources.py 更新。"""

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "题目来源.md"


def render():
    questions = json.loads((ROOT / "questions.json").read_text(encoding="utf8"))["questions"]
    roles = defaultdict(list)
    links = set()
    for q in questions:
        roles[q["direction"]].append(q)
        links.add(q["source"]["url"])
    lines = [
        "# 题库与公开资料",
        "",
        f"本版收录 {len(roles)} 个方向、{len(questions)} 道题，关联 {len(links)} 个公开资料链接。每道题均可查看出处。",
        "",
        "在「面试题库」搜索题号或关键词，点开题目即可查看出处及对应小节。下表中同一链接可能涉及多个岗位。统计按完整网址去重。",
        "",
        "公开资料包括个人面经、笔试题集、技术文章和学习资料。题干做了转述，参考要点由项目整理，题目难度与评分词组由项目标注。资料里的公司或时间信息以原作者自述为准，不能据此确认某家公司出过此题。原页面可能变更、下线或要求登录。",
        "",
        "## 岗位覆盖",
        "",
        "| 方向 | 基础 | 进阶 | 挑战 | 总计 |",
        "|---|---:|---:|---:|---:|",
    ]
    for role, items in roles.items():
        levels = Counter(q["level"] for q in items)
        lines.append(f"| {role} | {levels[1]} | {levels[2]} | {levels[3]} | {len(items)} |")
    for role, items in roles.items():
        groups = defaultdict(list)
        for q in items:
            if src := q.get("source"):
                groups[(src["title"], src["url"])].append(str(q["id"]))
        lines.extend(["", f"## {role}", "", "| 题号 | 资料 |", "|---|---|"])
        for (title, url), ids in groups.items():
            title = title.replace("|", r"\|").replace("[", r"\[").replace("]", r"\]")
            lines.append(f"| {'、'.join(ids)} | [{title}](<{url}>) |")
    lines.extend(["", "[返回使用说明](../README.md)", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(render(), encoding="utf-8", newline="\n")
