"""教学助教轻量本地检索降级实现（`RetrievalPort`）。

当 Milvus Lite 或向量依赖尚未安装/建库时，直接从 `data/chunks.jsonl` 或 `data/docs/*.md`
加载切片，采用「中英文关键词 + 停用词过滤 + IDF 加权 + 标题加权」的混合检索算法，
确保在无 Milvus 环境下也能精准命中课件分块并守住相关性阈值（`SCORE_THRESHOLD = 0.55`）。
"""

import json
import math
import re
from pathlib import Path

from contexts.teaching_assistant.domain.chunks import (
    RetrievedChunk,
    chunk_markdown_file,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
CHUNKS_FILE = DATA_DIR / "chunks.jsonl"
DOCS_DIR = DATA_DIR / "docs"

_EN_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_+#.-]*")
_ZH_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")

# 提问中常见的无信息量疑问/礼貌套话（去掉后仅保留核心知识术语）
_QUESTION_NOISE = (
    "请你帮我",
    "请帮我",
    "麻烦帮我",
    "能不能",
    "可不可以",
    "详细介绍一下",
    "简单介绍一下",
    "介绍一下",
    "介绍下",
    "解释一下",
    "解释下",
    "讲解一下",
    "讲一下",
    "讲讲",
    "说一下",
    "说说",
    "告诉我",
    "请问一下",
    "请问",
    "是什么东西",
    "是什么意思",
    "是什么原理",
    "是做什么的",
    "是干什么的",
    "有什么区别",
    "有什么作用",
    "有什么用",
    "有什么特点",
    "有什么优势",
    "有哪些区别",
    "有哪些",
    "有什么",
    "是怎么工作",
    "是怎么实现",
    "怎么实现",
    "怎么使用",
    "怎么用",
    "怎么理解",
    "如何使用",
    "如何实现",
    "如何理解",
    "什么是",
    "为什么",
    "怎么样",
    "怎么",
    "如何",
    "什么",
    "哪些",
    "哪一个",
    "一下",
    "帮我",
    "请问",
    "就是说",
    "也就是说",
    "换句话说",
    "简单来说",
    "通俗来说",
    "通俗一点",
    "差不多是吗",
    "差不多吗",
    "差不多",
    "意思就是",
    "意思是",
    "举个例子",
    "举例说明",
    "展开说说",
    "详细说说",
    "刚才说的",
    "上面说的",
    "不是吗",
    "是吗",
    "对吗",
    "对吧",
    "主要",
    "核心",
    "原理",
    "概念",
    "区别",
    "作用",
)

# 常见技术同义词归一（例如 关键词 <-> 关键字，提升口语追问召回）
_SYNONYM_MAP = (
    ("关键词", "关键字"),
    ("大语言模型", "大模型"),
    ("词嵌入", "embedding"),
)

_ZH_STOP_CHARS = set("的了吗呢啊呀吧哦嘛是在和与及或跟把被让对将就也都还很太更最这那我你他她它们")


def _normalize_synonyms(text: str) -> str:
    s = (text or "").lower()
    for src, dst in _SYNONYM_MAP:
        s = s.replace(src, dst)
    return s


def _strip_question_noise(text: str) -> str:
    cleaned = _normalize_synonyms(text).strip()
    for phrase in _QUESTION_NOISE:
        cleaned = cleaned.replace(phrase, " ")
    return cleaned


def _extract_tokens(text: str, *, strip_noise: bool = False) -> tuple[set[str], set[str]]:
    """提取 (英文技术词集合, 中文双字组集合)。"""
    raw = _strip_question_noise(text) if strip_noise else _normalize_synonyms(text)
    en_tokens = {
        tok
        for tok in _EN_TOKEN_RE.findall(raw)
        if len(tok) >= 2 and not tok.isdigit()
    }
    zh_grams: set[str] = set()
    for run in _ZH_RUN_RE.findall(raw):
        filtered = "".join(ch for ch in run if ch not in _ZH_STOP_CHARS)
        if len(filtered) == 1 and not en_tokens:
            zh_grams.add(filtered)
        elif len(filtered) >= 2:
            for i in range(len(filtered) - 1):
                zh_grams.add(filtered[i : i + 2])
    return en_tokens, zh_grams


class LocalChunksRetrieval:
    """无 Milvus 环境下的只读本地切片混合检索器（实现 `RetrievalPort`）。"""

    def __init__(
        self,
        chunks_file: Path = CHUNKS_FILE,
        docs_dir: Path = DOCS_DIR,
    ) -> None:
        self._records = self._load_records(chunks_file, docs_dir)
        self._index: list[dict] = []
        self._idf: dict[str, float] = {}
        self._build_index()

    def _load_records(self, chunks_file: Path, docs_dir: Path) -> list[dict]:
        if chunks_file.exists():
            records: list[dict] = []
            with chunks_file.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        records.append(json.loads(line))
            return records
        if docs_dir.exists():
            records = []
            for path in sorted(docs_dir.glob("*.md")):
                records.extend(
                    chunk_markdown_file(path.stem, path.read_text(encoding="utf-8"))
                )
            return records
        return []

    def _build_index(self) -> None:
        df: dict[str, int] = {}
        indexed: list[dict] = []
        for rec in self._records:
            content = rec.get("content", "")
            heading = " > ".join(rec.get("heading_path") or [])
            doc_name = rec.get("document_name", "")
            head_en, head_zh = _extract_tokens(f"{doc_name} {heading}")
            body_en, body_zh = _extract_tokens(content)
            all_en = head_en | body_en
            all_zh = head_zh | body_zh
            all_terms = all_en | all_zh
            for term in all_terms:
                df[term] = df.get(term, 0) + 1
            indexed.append(
                {
                    "rec": rec,
                    "heading": heading,
                    "text_lower": f"{doc_name} {heading} {content}".lower(),
                    "head_terms": head_en | head_zh,
                    "all_en": all_en,
                    "all_zh": all_zh,
                    "all_terms": all_terms,
                }
            )
        n_docs = max(1, len(indexed))
        self._idf = {
            term: math.log((n_docs + 1) / (freq + 1)) + 1.0
            for term, freq in df.items()
        }
        self._index = indexed

    def search(self, question: str, top_k: int) -> list[RetrievedChunk]:
        if not self._index:
            return []
        q_en, q_zh = _extract_tokens(question, strip_noise=True)
        # 若去噪后为空（例如极短提问），回退不去噪的提取
        if not q_en and not q_zh:
            q_en, q_zh = _extract_tokens(question, strip_noise=False)
        q_terms = q_en | q_zh
        if not q_terms:
            return []

        # 为每个查询词赋权：英文专有名词权重更高（2.2x），再乘以语料 IDF
        default_idf = math.log(len(self._index) + 1) + 1.0
        q_weights: dict[str, float] = {}
        for t in q_terms:
            base = 2.2 if t in q_en else 1.0
            q_weights[t] = base * self._idf.get(t, default_idf)
        total_q_weight = sum(q_weights.values()) or 1.0

        scored: list[tuple[float, float, dict, str]] = []
        for entry in self._index:
            matched = q_terms & entry["all_terms"]
            if not matched:
                continue
            matched_weight = sum(q_weights[t] for t in matched)
            coverage = matched_weight / total_q_weight

            # 英文专有名词完全命中或标题命中给予额外置信度加成
            head_matched = q_terms & entry["head_terms"]
            head_ratio = (
                sum(q_weights[t] for t in head_matched) / total_q_weight
                if head_matched
                else 0.0
            )

            # 必须覆盖足够比例的核心查询词，避免无关问题靠偶发单字过线
            en_hit_ratio = (len(q_en & entry["all_en"]) / len(q_en)) if q_en else 0.0
            if q_en and en_hit_ratio == 0:
                score = coverage * 0.45
            else:
                score = coverage * 0.84 + head_ratio * 0.16

            # 同分/高分排序细粒度打分：标题命中优先 + 词频密度优先
            text_lower = entry["text_lower"]
            tf_bonus = sum(min(5, text_lower.count(t)) for t in matched) * 0.01
            rank_score = score + head_ratio * 0.25 + tf_bonus

            if score > 0:
                scored.append((rank_score, min(0.99, round(score, 4)), entry["rec"], entry["heading"]))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            RetrievedChunk(
                chunk_id=rec.get("id", ""),
                document_name=rec.get("document_name", ""),
                chapter=rec.get("chapter", ""),
                heading_path=heading,
                text=rec.get("content", ""),
                score=score,
            )
            for _, score, rec, heading in scored[:top_k]
        ]
