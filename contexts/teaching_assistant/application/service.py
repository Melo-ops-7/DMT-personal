import re
import uuid
from collections.abc import Iterator

from contexts.teaching_assistant.domain.chunks import SCORE_THRESHOLD, RetrievedChunk
from contexts.teaching_assistant.domain.ports import (
    ConversationRecordPort,
    RetrievalPort,
)
from shared.infrastructure.llm.port import LLMPort
from shared.infrastructure.observability.logging import get_logger

logger = get_logger(__name__)

UNABLE_TO_ANSWER_REPLY = "暂未找到相关课件内容，无法回答，请换个问法或补充更多信息。"
GREETING_REPLY = (
    "你好！我是大码头学院的梁老师，可以根据课程讲义为你解答学习问题。\n\n"
    "你可以直接向我提问 **Transformer、PyTorch、深度学习、RAG 与向量检索、Milvus、大模型 Agent、LangGraph、MCP、Multi-Agent、知识图谱、Vue、Docker、Redis、Git、SQLite/NL2SQL** 等课程相关知识点。"
)
_GREETING_EXACT = {
    "你好",
    "您好",
    "你好呀",
    "你好啊",
    "嗨",
    "哈喽",
    "在吗",
    "在不在",
    "hi",
    "hello",
    "hey",
    "你是谁",
    "你能做什么",
    "你可以做什么",
    "介绍一下你自己",
}


_REALTIME_OUT_OF_SCOPE_CUES = (
    "今天天气",
    "明天天气",
    "天气怎么样",
    "气温多少",
    "下雨吗",
    "股价多少",
    "股票会涨",
    "现在几点",
    "今天几号",
    "汇率是多少",
)
_TECH_CONTEXT_CUES = ("agent", "工具", "tool", "api", "函数", "function", "调用", "示例", "mcp", "代码")


def _is_realtime_out_of_scope(question: str) -> bool:
    q = (question or "").strip().lower()
    if any(t in q for t in _TECH_CONTEXT_CUES):
        return False
    return any(c in q for c in _REALTIME_OUT_OF_SCOPE_CUES)


def _is_greeting(question: str) -> bool:
    norm = (question or "").strip().lower().strip("！!？?。.，,～~ ")
    return norm in _GREETING_EXACT
TOP_K = 5
ANSWER_SYSTEM_PROMPT = (
    "你是大码头学院的课程助教梁老师。请基于给定的课件分块和近期对话上下文回答学员问题，讲解知识点并尽量溯源。"
    "如果学员顺着你上一轮的课件讲解继续追问、求证概念、要求通俗解释或举例，请结合上一轮讲解与课件分块自然、准确地回应；"
    "若完全超出课程与课件范围，请如实说明，不要编造。"
    "回答请用简体中文，分段清晰；小标题直接用 **加粗**（例如 **一、核心概念**），可用 - 列表分点。"
    "严禁输出任何 # 号（绝对不要出现 #、##、### 标题符号）、> 引用符号或代码块标记。"
)

_MD_HEADING_RE = re.compile(r"^[ \t]*#{1,6}[ \t]*(.+)$", re.MULTILINE)
_EN_WORD_RE = re.compile(r"[a-z0-9][a-z0-9_+#.-]{1,}")
_ZH_WORD_RE = re.compile(r"[\u4e00-\u9fff]{2,}")
_FOLLOWUP_CUES = (
    "就是说",
    "也就是说",
    "换句话说",
    "意思是",
    "差不多",
    "是吗",
    "对吗",
    "对吧",
    "不是吗",
    "举个例子",
    "举例",
    "再详细",
    "展开讲",
    "展开说",
    "通俗",
    "刚才",
    "上面说",
    "那它",
    "那这个",
    "那这",
    "两者",
    "它们",
    "所以说",
    "为什么叫",
)
_FOLLOWUP_STOP = set("就是说差不多是吗对吗对吧请问一下可以能不能帮我讲讲说说什么怎么为什么哪些这里那个它们这个")


def _clean_reply_text(text: str) -> str:
    """移除回答中的所有 # 符号，将 Markdown 标题行转为加粗文本。"""
    cleaned = _MD_HEADING_RE.sub(lambda m: f"**{m.group(1).strip().strip('*')}**", text or "")
    return cleaned.replace("#", "")


def _normalize_compare(text: str) -> str:
    return (text or "").lower().replace("关键词", "关键字").replace("大语言模型", "大模型")


def _content_terms(text: str) -> set[str]:
    norm = _normalize_compare(text)
    terms = set(_EN_WORD_RE.findall(norm))
    for run in _ZH_WORD_RE.findall(norm):
        for i in range(len(run) - 1):
            bg = run[i : i + 2]
            if not all(ch in _FOLLOWUP_STOP for ch in bg):
                terms.add(bg)
    return terms


def _is_contextual_followup(question: str, prev_user: str, prev_assistant: str) -> bool:
    """判断当前提问是否顺着上一轮有效课件讲解进行追问/求证/举例。"""
    q_norm = _normalize_compare(question).strip()
    if not q_norm or not prev_assistant:
        return False
    prev_terms = _content_terms(f"{prev_user} {prev_assistant}")
    q_terms = _content_terms(q_norm)
    # 1) 提问直接提到了上一轮讲解里的概念术语（如「稀疏检索」「关键词检索」「BM25」）
    if q_terms & prev_terms:
        return True
    # 2) 短追问句式（如「能举个例子吗？」「通俗解释一下」）
    if len(q_norm) <= 24 and any(cue in q_norm for cue in _FOLLOWUP_CUES):
        return True
    return False


class TeachingAssistantService:
    def __init__(
        self,
        llm: LLMPort,
        retrieval: RetrievalPort,
        conversation_record: ConversationRecordPort,
    ):
        self._llm = llm
        self._retrieval = retrieval
        self._conversation_record = conversation_record

    def ask(self, question: str, student_id: str | None, conversation_id: str | None = None) -> dict:
        conversation_id = conversation_id or ("conv_" + uuid.uuid4().hex[:12])

        if _is_greeting(question):
            self._record(conversation_id, student_id, question, GREETING_REPLY, [])
            return {"reply": GREETING_REPLY, "sources": [], "conversationId": conversation_id}

        if _is_realtime_out_of_scope(question):
            self._record(conversation_id, student_id, question, UNABLE_TO_ANSWER_REPLY, [])
            return {"reply": UNABLE_TO_ANSWER_REPLY, "sources": [], "conversationId": conversation_id}

        history = self._load_recent_history(conversation_id)
        selected, is_followup = self._retrieve_with_context(question, history)
        if not selected and not is_followup:
            reply = UNABLE_TO_ANSWER_REPLY
            sources: list[dict] = []
        else:
            reply = _clean_reply_text(
                self._llm.chat(self._build_messages(question, selected, history=history)).content
            )
            sources = self._to_sources(selected)

        self._record(conversation_id, student_id, question, reply, sources)
        return {"reply": reply, "sources": sources, "conversationId": conversation_id}

    def ask_stream(
        self,
        question: str,
        student_id: str | None,
        conversation_id: str | None = None,
    ) -> Iterator[dict]:
        """以 SSE 事件流（meta / delta / done / error）返回答疑；完成后落库。"""
        conversation_id = conversation_id or ("conv_" + uuid.uuid4().hex[:12])

        if _is_greeting(question):
            yield {"type": "meta", "conversationId": conversation_id, "sources": []}
            yield {"type": "delta", "content": GREETING_REPLY}
            self._record(conversation_id, student_id, question, GREETING_REPLY, [])
            yield {"type": "done"}
            return

        if _is_realtime_out_of_scope(question):
            yield {"type": "meta", "conversationId": conversation_id, "sources": []}
            yield {"type": "delta", "content": UNABLE_TO_ANSWER_REPLY}
            self._record(conversation_id, student_id, question, UNABLE_TO_ANSWER_REPLY, [])
            yield {"type": "done"}
            return

        history = self._load_recent_history(conversation_id)
        selected, is_followup = self._retrieve_with_context(question, history)

        if not selected and not is_followup:
            reply = UNABLE_TO_ANSWER_REPLY
            sources: list[dict] = []
            yield {"type": "meta", "conversationId": conversation_id, "sources": sources}
            yield {"type": "delta", "content": reply}
        else:
            sources = self._to_sources(selected)
            yield {"type": "meta", "conversationId": conversation_id, "sources": sources}
            parts: list[str] = []
            try:
                for chunk in self._llm.stream(
                    self._build_messages(question, selected, history=history)
                ):
                    clean_chunk = (chunk or "").replace("#", "")
                    if clean_chunk:
                        parts.append(clean_chunk)
                        yield {"type": "delta", "content": clean_chunk}
            except Exception:
                logger.exception("teaching.ask_stream_failed", conversation_id=conversation_id)
                yield {"type": "error", "message": "回复生成失败，请稍后重试"}
                return
            reply = _clean_reply_text("".join(parts))

        self._record(conversation_id, student_id, question, reply, sources)
        yield {"type": "done"}

    def _load_recent_history(self, conversation_id: str, limit: int = 10) -> list[dict]:
        """读取当前会话最近若干轮消息（默认 5 轮 = 10 条），支撑顺着课件讲解的多轮追问。"""
        try:
            raw = self._conversation_record.list_messages(conversation_id, limit=limit, offset=0)
        except Exception:
            return []
        items = raw.get("items", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
        out: list[dict] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            msg = str(item.get("message") or item.get("content") or "").strip()
            if role in ("user", "assistant") and msg:
                out.append({"role": role, "message": msg, "sources": item.get("sources") or []})
        return out[-limit:]

    def _retrieve_with_context(
        self, question: str, history: list[dict]
    ) -> tuple[list[RetrievedChunk], bool]:
        """先直接检索当前问题；若未达阈值且属于上一轮课件话题的追问，结合上下文二次召回。"""
        hits = self._retrieval.search(question, TOP_K)
        selected = [h for h in hits if h.score >= SCORE_THRESHOLD]
        if selected:
            return selected, False

        # 找到最近一轮有效的课件回答（排除欢迎语和拒答提示）
        prev_assistant = ""
        prev_user = ""
        for idx in range(len(history) - 1, -1, -1):
            item = history[idx]
            if (
                item["role"] == "assistant"
                and item["message"] not in (UNABLE_TO_ANSWER_REPLY, GREETING_REPLY)
            ):
                prev_assistant = item["message"]
                if idx > 0 and history[idx - 1]["role"] == "user":
                    prev_user = history[idx - 1]["message"]
                break

        if not _is_contextual_followup(question, prev_user, prev_assistant):
            return [], False

        # 结合上一轮问题重新召回相关课件分块（保留出处，便于模型有据可依地回答追问）
        merged_hits: list[RetrievedChunk] = []
        for ctx_query in (f"{question} {prev_user}".strip(), prev_user):
            if not ctx_query:
                continue
            ctx_hits = [h for h in self._retrieval.search(ctx_query, TOP_K) if h.score >= SCORE_THRESHOLD]
            if ctx_hits:
                merged_hits = ctx_hits
                break
        if not merged_hits and hits:
            # 追问场景下若首轮检索已有弱相关候选（如 0.35+），一并作为补充参考
            merged_hits = [h for h in hits if h.score >= 0.30][:3]
        return merged_hits, True

    def list_conversations(
        self, user_id: str | None, limit: int = 10, offset: int = 0
    ) -> dict:
        return self._conversation_record.list_conversations(user_id, limit, offset)

    def list_messages(
        self, conversation_id: str, limit: int = 50, offset: int = 0
    ) -> dict:
        return self._conversation_record.list_messages(conversation_id, limit, offset)

    def delete_conversation(self, conversation_id: str, user_id: str | None) -> dict:
        deleted = self._conversation_record.delete_conversation(conversation_id, user_id)
        return {"deleted": deleted}

    def _record(
        self,
        conversation_id: str,
        user_id: str | None,
        question: str,
        reply: str,
        sources: list[dict],
    ) -> None:
        try:
            self._conversation_record.record_exchange(
                conversation_id=conversation_id,
                user_id=user_id,
                question=question,
                reply=reply,
                sources=sources,
            )
        except Exception:
            logger.warning("conversation_record_failed", conversation_id=conversation_id)

    @staticmethod
    def _to_source(hit: RetrievedChunk) -> dict:
        heading_path = hit.heading_path
        if hit.document_name and hit.document_name not in heading_path:
            heading_path = f"{hit.document_name} > {heading_path}"
        return {
            "chapterId": hit.chapter,
            "headingPath": heading_path,
            "sourceRef": hit.heading_path.rsplit(" > ", 1)[-1],
        }

    @staticmethod
    def _to_sources(hits: list[RetrievedChunk]) -> list[dict]:
        """将命中分块转为去重后的溯源来源（同一小节多个分块只保留一条）。"""
        seen: set[str] = set()
        sources: list[dict] = []
        for hit in hits:
            source = TeachingAssistantService._to_source(hit)
            key = source["headingPath"]
            if key in seen:
                continue
            seen.add(key)
            sources.append(source)
        return sources

    @staticmethod
    def _build_messages(
        question: str,
        hits: list[RetrievedChunk],
        history: list[dict] | None = None,
    ) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = [{"role": "system", "content": ANSWER_SYSTEM_PROMPT}]
        for item in (history or [])[-10:]:
            role = item.get("role")
            msg = str(item.get("message") or "").strip()
            if role in ("user", "assistant") and msg and msg not in (UNABLE_TO_ANSWER_REPLY, GREETING_REPLY):
                messages.append({"role": role, "content": msg[:1200]})
        context = (
            "\n\n".join(f"[{h.heading_path}]\n{h.text}" for h in hits)
            if hits
            else "（本轮为顺着上一轮课件讲解的追问，请结合上方对话历史中的课件要点作答）"
        )
        messages.append(
            {"role": "user", "content": f"课件分块：\n{context}\n\n学员问题：{question}"}
        )
        return messages
