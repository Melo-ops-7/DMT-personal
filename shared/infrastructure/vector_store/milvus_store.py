# -*- coding: utf-8 -*-
"""共享 Milvus Lite 向量存储封装（dense 默认 / hybrid 开关）。

把 `sales_assistant` 与 `teaching_assistant` 重复的 Milvus 建库、加载、
混合检索（dense IP + sparse BM25 加权融合）逻辑收口到一处，并延迟导入
`langchain_milvus`，保证无向量库依赖的单元测试/Windows 轻环境可正常启动。
"""

import os
from typing import Any

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

DENSE_INDEX = {"metric_type": "IP", "index_type": "FLAT"}
SPARSE_INDEX = {"metric_type": "BM25", "index_type": "SPARSE_INVERTED_INDEX"}
VECTOR_FIELDS = ["dense", "sparse"]
GRPC_OPTIONS = {"grpc.keepalive_time_ms": 2**31 - 1}
HYBRID_WEIGHTS = [0.7, 0.3]


def build_milvus_collection(
    documents: list[Any],
    embedding: Any,
    collection_name: str,
    uri: str,
    drop_old: bool = True,
) -> None:
    """将 LangChain Document 列表写入 Milvus（同时建 dense + sparse BM25 索引）。"""
    from langchain_milvus import BM25BuiltInFunction, Milvus

    Milvus.from_documents(
        documents=documents,
        embedding=embedding,
        collection_name=collection_name,
        builtin_function=BM25BuiltInFunction(),
        index_params=[DENSE_INDEX, SPARSE_INDEX],
        vector_field=VECTOR_FIELDS,
        connection_args={
            "uri": uri,
            "grpc_options": GRPC_OPTIONS,
        },
        consistency_level="Bounded",
        drop_old=drop_old,
    )


class MilvusStore:
    """共享 Milvus 检索客户端：支持 dense 与 hybrid（dense + BM25）检索。"""

    def __init__(
        self,
        uri: str,
        embedding: Any,
        collection_name: str,
        retrieval_mode: str = "dense",
        top_k: int = 4,
    ) -> None:
        self._uri = uri
        self._embedding = embedding
        self._collection_name = collection_name
        self._retrieval_mode = retrieval_mode
        self._top_k = top_k
        self._vectorstore = self._load()

    def _load(self):
        from langchain_milvus import BM25BuiltInFunction, Milvus

        connection_args = {"uri": self._uri, "grpc_options": GRPC_OPTIONS}
        if self._retrieval_mode == "hybrid":
            return Milvus(
                embedding_function=self._embedding,
                collection_name=self._collection_name,
                vector_field=VECTOR_FIELDS,
                builtin_function=BM25BuiltInFunction(),
                index_params=[DENSE_INDEX, SPARSE_INDEX],
                connection_args=connection_args,
            )
        return Milvus(
            embedding_function=self._embedding,
            collection_name=self._collection_name,
            vector_field="dense",
            index_params=[DENSE_INDEX],
            connection_args=connection_args,
        )

    def similarity_search_with_score(
        self, question: str, top_k: int | None = None
    ) -> list[tuple[Any, float]]:
        """执行相似度检索并返回 `(Document, score)` 列表。"""
        k = top_k if top_k is not None else self._top_k
        if self._retrieval_mode == "hybrid":
            return self._vectorstore.similarity_search_with_score(
                question,
                k=k,
                ranker_type="weighted",
                ranker_params={"weights": HYBRID_WEIGHTS},
            )
        return self._vectorstore.similarity_search_with_score(question, k=k)
