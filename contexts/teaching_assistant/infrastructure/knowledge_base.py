# -*- coding: utf-8 -*-
"""教学助教课程知识库：BGE-M3 / DashScope + Milvus Lite 语义检索（dense 默认 / hybrid 开关）。

- build_knowledge_base：一次性建库（读 data/chunks.jsonl → 写入 Milvus）
- MilvusKnowledgeBase：运行时检索适配器（委托 shared MilvusStore）
"""

import json
from pathlib import Path

from langchain_core.documents import Document

from contexts.teaching_assistant.domain.chunks import RetrievedChunk
from shared.infrastructure.vector_store.milvus_store import (
    DENSE_INDEX,
    GRPC_OPTIONS,
    HYBRID_WEIGHTS,
    SPARSE_INDEX,
    VECTOR_FIELDS,
    MilvusStore,
    build_milvus_collection,
)

COLLECTION_NAME = "teaching_assistant_chunks"

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
CHUNKS_FILE = DATA_DIR / "chunks.jsonl"
DEFAULT_MILVUS_URI = str(PROJECT_ROOT / "data" / "milvus_teaching.db")


def default_milvus_uri() -> str:
    """返回默认 Milvus Lite 数据库文件路径，供外部（如配置装配）引用。"""
    return DEFAULT_MILVUS_URI


def _load_chunks(chunks_file: Path = CHUNKS_FILE) -> list[Document]:
    """读 chunks.jsonl，把每条切片记录转为 langchain Document。"""
    if not chunks_file.exists():
        raise FileNotFoundError(
            f"未找到切片文件 {chunks_file}，请先运行 build_chunks 生成"
        )

    documents: list[Document] = []
    with chunks_file.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            documents.append(
                Document(
                    page_content=record["content"],
                    metadata={
                        "chunk_id": record["id"],
                        "document_name": record["document_name"],
                        "chapter": record["chapter"],
                        "heading_path": " > ".join(record["heading_path"]),
                        "chunk_index": record["chunk_index"],
                        "total_chunks": record["total_chunks"],
                        "source": "teaching_assistant_chunks",
                    },
                )
            )
    return documents


def build_knowledge_base(
    chunks_file: Path = CHUNKS_FILE,
    uri: str | None = None,
    embedding=None,
    drop_old: bool = True,
) -> int:
    """一次性建库：读 chunks.jsonl → 写入 Milvus（dense + sparse）。"""
    documents = _load_chunks(chunks_file)
    if not documents:
        raise ValueError(f"{chunks_file} 中没有切片记录，请先运行 build_chunks")

    if embedding is None:
        from shared.infrastructure.config import get_settings
        from shared.infrastructure.embeddings import get_embeddings

        embedding = get_embeddings(get_settings())

    build_milvus_collection(
        documents=documents,
        embedding=embedding,
        collection_name=COLLECTION_NAME,
        uri=uri or default_milvus_uri(),
        drop_old=drop_old,
    )
    print(
        f"入库完成，共 {len(documents)} 条切片写入 Milvus 集合「{COLLECTION_NAME}」"
    )
    return len(documents)


class MilvusKnowledgeBase:
    """Milvus 检索适配器：加载集合，按 dense（默认）或 hybrid 检索 top-k。"""

    def __init__(
        self, uri: str, embedding, retrieval_mode: str = "dense", top_k: int = 5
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

    def search(self, question: str, top_k: int | None = None) -> list[RetrievedChunk]:
        """检索与问题最相关的课件切片。"""
        results = self._store.similarity_search_with_score(question, top_k=top_k)
        return [
            RetrievedChunk(
                chunk_id=doc.metadata.get("chunk_id", ""),
                document_name=doc.metadata.get("document_name", ""),
                chapter=doc.metadata.get("chapter", ""),
                heading_path=doc.metadata.get("heading_path", ""),
                text=doc.page_content,
                score=round(float(score), 4),
            )
            for doc, score in results
        ]
