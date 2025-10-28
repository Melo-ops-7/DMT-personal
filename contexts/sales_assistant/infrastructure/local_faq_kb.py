"""本地 Markdown FAQ 检索兜底适配器（不依赖 Milvus 与 DashScope）。

读取 `contexts/sales_assistant/data/*.md`（与 `knowledge_base.py` 相同的 `### 标题` 格式），
使用关键词 + 中文 bi-gram 相似度检索并返回 `FaqHit` 列表，确保无向量库环境下
FR-003（报名/就业咨询）与 FR-004（学习咨询）开箱即用。
"""

import re
from dataclasses import dataclass
from pathlib import Path

from contexts.sales_assistant.domain.faq import FAQ_TOP_K, FaqHit

DEFAULT_FAQ_DIR = Path(__file__).resolve().parents[1] / "data"

_STOP_CHARS = set(" \t\r\n，。？！、；：\"'“”‘’（）()【】[]-—_?!/.,的了呢吗吧呀啊是我在有和与及或什么怎么如何可以能否请问一下")


@dataclass(frozen=True)
class _FaqEntry:
    question: str
    keywords: tuple[str, ...]
    content: str
    bigrams: frozenset[str]


def _extract_bigrams(text: str) -> frozenset[str]:
    cleaned = "".join(ch for ch in text.lower() if ch not in _STOP_CHARS)
    if len(cleaned) < 2:
        return frozenset({cleaned}) if cleaned else frozenset()
    return frozenset(cleaned[i : i + 2] for i in range(len(cleaned) - 1))


def _parse_faq_markdown(markdown_text: str) -> list[_FaqEntry]:
    entries: list[_FaqEntry] = []
    sections = re.split(r"(?m)^###\s+", markdown_text)
    for sec in sections[1:]:
        lines = [line.strip() for line in sec.strip().splitlines()]
        if not lines:
            continue
        question = lines[0].strip()
        if not question:
            continue
        keywords: list[str] = []
        body_lines: list[str] = []
        for line in lines[1:]:
            if not line:
                continue
            if line.startswith("关键词：") or line.startswith("关键词:"):
                raw_kw = line.split("：", 1)[-1] if "：" in line else line.split(":", 1)[-1]
                keywords.extend(
                    tok.strip().lower()
                    for tok in re.split(r"[\s,，、;；/]+", raw_kw)
                    if tok.strip()
                )
            else:
                body_lines.append(line)
        body = "\n".join(body_lines).strip()
        if not body:
            continue
        full_content = f"{question}\n\n{body}"
        entries.append(
            _FaqEntry(
                question=question,
                keywords=tuple(keywords),
                content=full_content,
                bigrams=_extract_bigrams(question + " " + " ".join(keywords)),
            )
        )
    return entries


class LocalMarkdownFaqKB:
    """本地 Markdown FAQ 知识库检索器（Milvus 未构建时的自动兜底实现）。"""

    def __init__(self, data_dir: Path = DEFAULT_FAQ_DIR, top_k: int = FAQ_TOP_K) -> None:
        self._data_dir = Path(data_dir)
        self._top_k = top_k
        self._entries = self._load_entries()

    def _load_entries(self) -> list[_FaqEntry]:
        if not self._data_dir.is_dir():
            return []
        entries: list[_FaqEntry] = []
        for md_file in sorted(self._data_dir.glob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            entries.extend(_parse_faq_markdown(text))
        return entries

    def search(self, question: str, top_k: int | None = None) -> list[FaqHit]:
        """按关键词命中 + 标题 bi-gram 重叠打分，返回按分数降序排列的 FAQ 片段。"""
        query = (question or "").strip().lower()
        if not query or not self._entries:
            return []

        limit = top_k or self._top_k
        q_bigrams = _extract_bigrams(query)
        scored: list[FaqHit] = []

        for entry in self._entries:
            kw_hits = [kw for kw in entry.keywords if kw in query]
            overlap = len(q_bigrams & entry.bigrams)
            bigram_ratio = overlap / max(1, len(q_bigrams))

            score = 0.0
            if kw_hits:
                # 精确命中主题关键词：1 个关键词即达到有效阈值，多个命中进一步抬高排序
                longest_kw = max(len(k) for k in kw_hits)
                score = min(0.98, 0.72 + 0.08 * (len(kw_hits) - 1) + 0.02 * min(longest_kw, 4) + 0.12 * bigram_ratio)
            elif overlap >= 2:
                score = min(0.88, 0.45 + 0.55 * bigram_ratio)
            else:
                score = round(0.4 * bigram_ratio, 4)

            if score > 0:
                scored.append(
                    FaqHit(
                        question=entry.question,
                        content=entry.content,
                        score=round(score, 4),
                    )
                )

        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[:limit]
