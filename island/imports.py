"""本地文本与老版本成绩导入。只读取用户明确选中的文件。"""

import csv
import hashlib
import io
import json
import math
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from zipfile import ZipFile

from fastapi import HTTPException

from island.bank import BANK
from scoring import DIMENSIONS

MAX_BYTES = 5 * 1024 * 1024
MAX_CHARS = 24000


def extract_document(name, data):
    if not data:
        raise HTTPException(400, "请上传非空文件。")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "文件过大，请使用 5 MB 以内的文件。")
    suffix = Path(name).suffix.lower()
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader

            if b"%PDF-" not in data[:1024]:
                raise HTTPException(400, "文件不是可读的 PDF，请确认格式或粘贴文字。")
            document = PdfReader(io.BytesIO(data))
            if document.is_encrypted or len(document.pages) > 20:
                raise HTTPException(400, "请使用未加密、20 页以内的 PDF。")
            parts = []
            for page in document.pages:
                parts.append((page.extract_text() or "")[: MAX_CHARS + 1])
                if sum(map(len, parts)) > MAX_CHARS:
                    break
            text = "\n".join(parts)
        elif suffix == ".docx":
            from docx import Document

            with ZipFile(io.BytesIO(data)) as archive:
                if (
                    len(archive.filelist) > 500
                    or sum(f.file_size for f in archive.filelist) > 24 * 1024 * 1024
                ):
                    raise HTTPException(400, "文档内容过大，请改为粘贴文本。")
            doc = Document(io.BytesIO(data))
            parts = [p.text for p in doc.paragraphs]
            for table in doc.tables:
                for row in table.rows:
                    parts.extend(c.text for c in row.cells)
            text = "\n".join(parts)
        elif suffix in (".txt", ".md"):
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = data.decode("gb18030")
        else:
            raise HTTPException(400, "支持 PDF、DOCX、TXT 和 Markdown 文本。")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "无法读取该文件，请确认文件格式，或直接粘贴文字。") from None
    text = text.strip()
    if not text or "\x00" in text:
        raise HTTPException(400, "没有提取到文字。扫描图片请先转成文本再粘贴。")
    return {"text": text[:MAX_CHARS], "truncated": len(text) > MAX_CHARS}


def read_legacy(data):
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "CSV 不能超过 5 MB。")
    if not data:
        raise HTTPException(400, "CSV 不能为空。")
    mapped = {q["question"]: i for i, q in BANK.items()}
    rows, ignored = [], 0
    try:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        titles = ["时间", "方向", "题目", "综合得分", "技术准确性", *DIMENSIONS[1:]]
        if not reader.fieldnames or not set(titles).issubset(reader.fieldnames):
            raise HTTPException(400, "请选择旧版 AI 面试官生成的 records.csv。")
        for i, r in enumerate(reader):
            if i >= 10000:
                raise HTTPException(400, "一次最多导入一万行记录。")
            try:
                qid = mapped[r["题目"]]
                at = datetime.strptime(r["时间"], "%Y-%m-%d %H:%M").replace(
                    tzinfo=timezone(timedelta(hours=8))
                )
                numbers = [float(r[k]) for k in titles[3:]]
                if not all(math.isfinite(n) and 0 <= n <= 100 for n in numbers):
                    raise ValueError
                if at.year < 2000 or at > datetime.now(UTC) + timedelta(minutes=5):
                    raise ValueError
                line = json.dumps([r[k] for k in titles], ensure_ascii=False).encode()
                fingerprint = hashlib.sha256(line).hexdigest()
                rows.append((qid, int(at.timestamp()), numbers, fingerprint))
            except (ValueError, KeyError, TypeError):
                ignored += 1
    except (csv.Error, UnicodeError):
        raise HTTPException(400, "文件格式错误，请使用 UTF-8 编码的 CSV。") from None
    return rows, ignored
