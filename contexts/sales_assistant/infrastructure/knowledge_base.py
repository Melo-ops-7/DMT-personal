# -*- coding: utf-8 -*-
"""销售 FAQ 知识库：BGE-M3 / DashScope + Milvus Lite 语义检索（dense 默认 / hybrid 开关）。

- MilvusKnowledgeBase：运行时检索适配器（委托 shared MilvusStore）
- build_knowledge_base：一次性建库（读 data/*.md → 清洗 → 按 ### 切 FAQ → 写入 Milvus）
"""

import html
import re
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter

from contexts.sales_assistant.domain.faq import FaqHit
from shared.infrastructure.vector_store.milvus_store import (
    DENSE_INDEX,
    GRPC_OPTIONS,
    HYBRID_WEIGHTS,
    SPARSE_INDEX,
    VECTOR_FIELDS,
    MilvusStore,
    build_milvus_collection,
)

COLLECTION_NAME = "sales_assistant_faq"

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DEFAULT_MILVUS_URI = str(PROJECT_ROOT / "data" / "milvus_sales_faq.db")


def default_milvus_uri() -> str:
    """返回默认 Milvus Lite 数据库文件路径，供外部（如配置装配）引用。"""
    return DEFAULT_MILVUS_URI


def clean_markdown(text: str) -> str:
    """清洗 Markdown：HTML 解码、统一换行、删除分隔线、压缩空行。"""
    text = html.unescape(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    lines = []
    for line in text.split("\n"):
        line = line.strip()
        if line == "-":
            continue
        if re.fullmatch(r"[-*_]{3,}", line):
            continue
        lines.append(line)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_by_markdown_header(markdown_text: str, source: str) -> list[Document]:
    """按 ### 标题切分 FAQ，标题作为 question 写入 metadata 与正文。"""
    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("###", "question")], strip_headers=True
    )
    faq_documents = []
    for doc in splitter.split_text(markdown_text):
        question = doc.metadata.get("question", "").strip()
        if not question:
            continue
        content = f"{question}\n\n{doc.page_content.strip()}"
        faq_documents.append(
            Document(
                page_content=content,
                metadata={
                    "question": question,
                    "source": source,
                    "category": "sales_assistant_faq",
                },
            )
        )
    return faq_documents


def build_knowledge_base(
    data_dir: Path = DATA_DIR,
    uri: str | None = None,
    embedding=None,
    drop_old: bool = True,
) -> None:
    """一次性建库：读 data/*.md → 清洗 → 按 ### 切 FAQ → 写入 Milvus（dense + sparse）。"""
    md_files = sorted(data_dir.glob("*.md"))
    if not md_files:
        raise FileNotFoundError(f"目录 {data_dir} 下没有找到任何 .md 文件")

    faq_documents: list[Document] = []
    for md_file in md_files:
        markdown_text = clean_markdown(md_file.read_text(encoding="utf-8"))
        faq_documents.extend(
            _split_by_markdown_header(markdown_text, source=md_file.name)
        )

    if not faq_documents:
        raise ValueError("没有从任何 Markdown 文件中识别到 FAQ，请检查 ### 标题格式")

    for i, doc in enumerate(faq_documents, start=1):
        doc.metadata["question_id"] = f"Q{i:03d}"

    if embedding is None:
        from shared.infrastructure.config import get_settings
        from shared.infrastructure.embeddings import get_embeddings

        embedding = get_embeddings(get_settings())

    build_milvus_collection(
        documents=faq_documents,
        embedding=embedding,
        collection_name=COLLECTION_NAME,
        uri=uri or default_milvus_uri(),
        drop_old=drop_old,
    )
    print(
        f"入库完成，共 {len(faq_documents)} 条 FAQ 写入 Milvus 集合「{COLLECTION_NAME}」"
    )


class MilvusKnowledgeBase:
    """Milvus 检索适配器：加载集合，按 dense（默认）或 hybrid 检索 top-k。"""

    def __init__(
        self, uri: str, embedding, retrieval_mode: str = "dense", top_k: int = 4
    ):
        self._uri = uri
        self._embedding = embedding
        self._retrieval_mode = retrieval_mode
        self._top_k = top_k
        self._store = MilvusStore(
            uri=uri,
            embedding=embedding,
            collection_name=COLLECTION_NAME,
            retrieval_mode=retrieval_mode,
            top_k=top_k,
        )

    def search(self, question: str, top_k: int | None = None) -> list[FaqHit]:
        """检索与问题最相关的 FAQ。"""
        results = self._store.similarity_search_with_score(question, top_k=top_k)
        return [
            FaqHit(
                question=doc.metadata.get("question", ""),
                content=doc.page_content,
                score=round(float(score), 4),
            )
            for doc, score in results
        ]
