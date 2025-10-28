"""销售助手对话服务。

负责一次完整对话的处理流程：
1. 识别用户意图（方向引导 / 课程介绍 / 报名 FAQ / 学习 FAQ / 留资）；
2. 结合会话记忆中的方向与岗位，决定后续动作；
3. 分派到具体处理器：留资、知识库 FAQ 问答、课程分类引导（一级→二级→课程）；
4. 把最新识别到的方向/岗位写回会话记忆，并返回结构化结果。
"""

import html
import json
import re
import uuid
from collections.abc import Iterator

from shared.infrastructure.llm.json_helper import call_llm_json_dict
from shared.infrastructure.llm.port import LLMPort
from shared.infrastructure.memory.port import MemoryPort
from shared.infrastructure.observability.logging import get_logger

from contexts.sales_assistant.domain.catalog import (
    DEFAULT_SUBJECTS,
    CourseInfo,
    SubjectNode,
)
from contexts.sales_assistant.domain.directions import find_child, find_child_exact, normalize_direction
from contexts.sales_assistant.domain.faq import (
    FAQ_MIN_SCORE,
    FAQ_NO_MATCH_REPLY,
    FAQ_SYSTEM_PROMPT,
    FAQ_TOP_K,
)
from contexts.sales_assistant.domain.ports import (
    CourseCatalogPort,
    KnowledgeBasePort,
    SalesConversationPort,
    VipReportPort,
)
from contexts.sales_assistant.infrastructure.repository import SalesRepository

logger = get_logger("sales_assistant")

# 课程列表无匹配时的提示，并引导留资
NO_COURSE_REPLY = "抱歉，暂未找到与你方向/岗位匹配的课程。你可以留下联系方式（电话/微信），我们安排顾问老师为你介绍。"
# 留资场景下未提取到联系方式时的追问话术
LEAD_ASK_CONTACT_REPLY = (
    "请填写下方表格中的姓名和联系方式并发送，我们会安排顾问老师尽快联系您："
)
# 留资成功后的确认话术
LEAD_SAVED_REPLY = "已为你登记，顾问老师会尽快联系你。"
# 闲聊 / 无关话题拦截引导话术（严格不回答无关问题，拉回课程咨询规范）
OFF_TOPIC_REPLY = (
    "您好，我是大码头学院的专属课程顾问，仅提供课程体系介绍、学习方向咨询、报名开通说明及顾问预约服务，"
    "暂不支持闲聊或其他无关问题。请点击下方课程方向浏览，或直接告诉我您想了解的技术方向。"
)

# 允许的意图取值集合；LLM 返回其他值时统一回退为 direction_guide
_VALID_INTENTS = {
    "direction_guide",  # 方向引导 / 打招呼开场
    "course_intro",  # 课程介绍/推荐
    "enrollment_faq",  # 报名相关 FAQ
    "study_faq",  # 学习相关 FAQ
    "lead_capture",  # 留资（收集联系方式）
    "off_topic",  # 闲聊或与本平台课程/学习/报名无关的问题
}

# 意图识别用的系统提示词：由 LLM 统一识别闲聊越界与各种非规范留资表达
_INTENT_SYSTEM_PROMPT = (
    "你是大码头学院的售前课程顾问意图分类器。请严格判断用户消息的意图，仅输出 JSON，不要输出其他任何文字。\n"
    "意图取值与严格判定标准：\n"
    "- lead_capture：用户明确表示想报名/开通/留资/让顾问联系，或者消息中以任何形式（含非规范表达）留下了联系方式，"
    "例如：常规手机号、空格/横杠分隔的号码、中文汉字数字手机号（如「一三八…」）、微信号（vx/v/威信/绿泡泡等）、QQ/企鹅号、邮箱等；"
    "只要消息中疑似包含联系方式，必须判定为 lead_capture 并将 has_contact 设为 true；\n"
    "- course_intro：用户想了解大码头学院的课程、方向、子分类或具体课程介绍/推荐（含点击四大方向/子菜单名）；\n"
    "- direction_guide：用户打招呼（如「你好」「在吗」）或表达想学编程/转行/选学习方向；\n"
    "- enrollment_faq：咨询本平台的报名流程、缴费、学费价格/优惠、合同、开通权限、VIP 有效期/24个月、服务时长、就业/试用期保障、换老师、跑路/靠谱性顾虑等；\n"
    "- study_faq：咨询学习模式与教学服务（1对1答疑/作业批改/闯关/内推）、直播还是录播、理论还是实战、学习周期/每天学多久、零基础/文科/转行/在职能否学、买书、老师在线时间、毕业设计、证书、自学/网课对比、培训机构面试官看法、前端后端区别、AI岗位与前景、薪资待遇、35岁中年危机、互联网加班、考研还是就业、AI泡沫与失业担忧等与求学/转行/就业直接相关的咨询；\n"
    "- off_topic：一切与大码头学院课程、选课、报名、学习服务无关的闲聊或问题，例如：天气、笑话、讲故事、情感聊天、"
    "娱乐八卦、新闻、百科问答、写诗作文、翻译、让助手直接写代码/做题/写作业/算命等。\n"
    'JSON 格式：{"intent": "<direction_guide|course_intro|enrollment_faq|study_faq|lead_capture|off_topic>", '
    '"has_contact": <true|false>, '
    '"direction": "<用户本轮明确提到的学习方向，如 人工智能/前端开发/后端开发/数据库开发，未提及则空字符串>", '
    '"position": "<仅当用户明确说出具体子分类或岗位（如 算法岗/应用开发岗/公共知识/Java基础/JavaEE/框架技术/JavaScript/jquery 等）时填写；'
    '若用户只提大方向（如 人工智能/大模型/后端/Java/前端/数据库），必须留空字符串，禁止替用户猜测岗位>"}'
)

# 「查看当前方向全部课程」的触发关键词
_ALL_COURSES_PHRASES = ("全部", "所有", "都看看", "都介绍", "全看看", "都要", "都想看")

# AI 岗位反幻觉校验词：只有原话出现明确线索时才允许锁定到对应细分岗位
_AI_POSITION_CUES: dict[str, tuple[str, ...]] = {
    "大模型应用开发岗": ("应用", "agent", "rag", "知识图谱", "智能体", "langchain"),
    "大模型算法开发岗": ("算法", "微调", "lora", "transformer", "算力", "训练", "原理"),
    "大模型公共知识": ("公共", "通识", "基础概念"),
}


def _wants_all_in_direction(text: str | None) -> bool:
    if not text or not isinstance(text, str):
        return False
    t = text.strip().lower()
    return any(p in t for p in _ALL_COURSES_PHRASES)


def _wants_all_catalog(text: str | None) -> bool:
    """用户明确要求查看「全部 / 全部课程 / 所有课程」（未指定单一方向）。"""
    if not text or not isinstance(text, str):
        return False
    t = text.strip().lower()
    if t in ("全部", "全部课程", "所有课程", "看全部", "查看全部", "查看全部课程"):
        return True
    return ("全部" in t or "所有" in t) and ("课程" in t or len(t) <= 6)


def _strip_hallucinated_ai_position(position: str | None, raw_message: str) -> str | None:
    """若用户仅笼统提问「大模型」（未提及应用/算法/公共等细分线索）但 LLM 自行臆测了 AI 岗位，则清空回到岗位引导。"""
    if not position or not isinstance(position, str):
        return position
    msg = (raw_message or "").strip().lower()
    if "大模型" not in msg:
        return position.strip()
    pos = position.strip()
    cues = _AI_POSITION_CUES.get(pos)
    if cues and not any(c in msg for c in cues):
        return ""
    return pos

# 课程介绍类表述的确定性关键词：命中即纠正为 course_intro，避免被 LLM 误判为 FAQ。
_COURSE_INTRO_PHRASES = (
    "课程介绍",
    "介绍课程",
    "有哪些课程",
    "有什么课程",
    "什么课程",
    "课程有哪些",
    "推荐课程",
    "课程推荐",
    "有哪些课",
    "有什么课",
    "什么课",
    "推荐课",
    "怎么选课",
    "哪几门课",
)


def _is_course_intro_utterance(text: str | None) -> bool:
    """判断消息是否在询问「介绍/推荐课程」，用于纠正 LLM 对 FAQ 意图的误判。"""
    if not text or not isinstance(text, str):
        return False
    t = text.strip().lower()
    if any(p in t for p in _COURSE_INTRO_PHRASES):
        return True
    # 覆盖「介绍一下课程」「介绍下课程」这类中间被语气词隔开的表述
    return ("介绍" in t) and ("课程" in t)


# 咨询联系方式的确定性关键词：命中即拉入 lead_capture 以便弹出联系表格
_CONTACT_INQUIRY_PHRASES = (
    "怎么联系",
    "如何联系",
    "联系你们",
    "联系老师",
    "联系客服",
    "联系顾问",
    "联系方式",
    "联系电话",
    "客服电话",
    "客服微信",
    "老师微信",
    "加微信",
    "找老师",
    "怎么找你们",
    "电话是多少",
    "微信是多少",
)


def _is_contact_inquiry(text: str | None) -> bool:
    """判断用户是否在询问如何联系老师/客服。"""
    if not text or not isinstance(text, str):
        return False
    t = text.strip().lower()
    return any(p in t for p in _CONTACT_INQUIRY_PHRASES)

# 联系方式提取用的系统提示词：由 LLM 理解并归一化各种非规范联系方式表达
_CONTACT_SYSTEM_PROMPT = (
    "你是教育平台的销售线索信息抽取助手。用户回复往往不规范，请你仔细判断用户消息中是否留下了联系方式，仅输出 JSON，不要输出其他内容。\n"
    "抽取与归一化规则：\n"
    "1. 手机号：支持常规 11 位数字、带空格/横杠/点号分隔（如 138 1234 5678、138-1234-5678）、"
    "中文汉字/谐音数字（如「一三八零零一三八零零零」「幺三九…」），请统一转为连续的阿拉伯数字；\n"
    "2. 微信：识别「微信/vx/v/V/威信/绿泡泡/微信号」后的账号（如 vx:abc_123 -> 微信:abc_123）；\n"
    "3. QQ / 邮箱：识别 QQ/企鹅号（如 QQ:123456）或邮箱地址；\n"
    "4. 如果消息中没有留下任何可联系到用户的有效方式，contact 必须输出空字符串 \"\"，严禁编造；\n"
    "5. remark 记录用户的称呼、方便联系时间、想咨询的课程或补充诉求（无则空字符串）。\n"
    'JSON 格式：{"has_contact": <true|false>, "contact": "<归一化后的联系方式，无则空字符串>", "remark": "<备注，无则空字符串>"}'
)

# 课程推荐话术组织用的系统提示词
_COURSE_SYSTEM_PROMPT = (
    "你是教育平台的销售顾问。用户想了解某个分类下的课程，请根据课程列表"
    "客观、简洁地介绍这些课程，只介绍课程名称与核心内容，"
    "不要展示课时和价格，"
    "不要假设或提及用户的学习路径、已有基础或学习进度，也不要虚构课程列表之外的信息。"
)

# 单门课程详情咨询系统提示词
_SINGLE_COURSE_SYSTEM_PROMPT = (
    "你是大码头学院的售前课程顾问。用户正在咨询某门具体课程的资讯，请严格根据提供的课程信息"
    "客观、清晰地介绍课程核心内容与适合了解的技术方向，不要虚构未提供的信息；"
    "同时自然告知用户：课程视频需开通相应课程权限后观看，如需了解详细大纲、试听或开通方式，"
    "可以直接留下联系方式（电话/微信），由课程顾问老师一对一协助。"
)


def _format_duration_text(duration_seconds) -> str:
    """将课程总时长（秒）格式化为友好中文（不展示课时与价格，仅展示时长）。"""
    try:
        secs = int(round(float(duration_seconds or 0)))
    except (TypeError, ValueError):
        return ""
    if secs <= 0:
        return ""
    total_mins = max(1, round(secs / 60))
    hours, mins = divmod(total_mins, 60)
    if hours and mins:
        return f"约 {hours} 小时 {mins} 分钟"
    if hours:
        return f"约 {hours} 小时"
    return f"约 {mins} 分钟"


def _find_node(nodes, node_id: str) -> SubjectNode | None:
    """按 id 在分类树中递归查找节点。"""
    for n in nodes:
        if n.id == node_id:
            return n
        found = _find_node(n.children, node_id)
        if found:
            return found
    return None


class SalesChatService:
    """销售助手对话服务：编排意图识别、会话记忆、课程分类、FAQ 与留资。"""

    def __init__(
        self,
        llm: LLMPort,
        memory: MemoryPort,
        repo: SalesRepository,
        vip_report: VipReportPort,
        kb: KnowledgeBasePort,
        faq_top_k: int = FAQ_TOP_K,
        catalog: CourseCatalogPort | None = None,
        conversation_record: SalesConversationPort | None = None,
    ):
        """
        Args:
            llm: 大模型调用端口，用于意图识别、信息抽取与话术生成。
            memory: 会话记忆端口，按 conversation_id 保存方向/岗位等状态。
            repo: 销售数据仓储，用于保存线索。
            vip_report: VIP 线索上报端口，留资成功后触发上报。
            kb: 知识库检索端口，用于 FAQ 语义检索。
            faq_top_k: FAQ 检索返回的条数上限。
            catalog: 课程分类目录端口；为空时用内置兜底分类，课程查询返回空。
            conversation_record: 可选销售会话记录端口（source="sales"）。
        """
        self._llm = llm
        self._memory = memory
        self._repo = repo
        self._vip_report = vip_report
        self._kb = kb
        self._faq_top_k = faq_top_k
        self._catalog = catalog
        self._conversation_record = conversation_record
        self._tree_cache: list[SubjectNode] | None = None

    def chat(
        self,
        conversation_id: str | None,
        message: str,
        source: str,
        user_id: str | None = None,
    ) -> dict:
        """处理一条用户消息，返回本轮对话结果并落库会话记录。"""
        conv_id = conversation_id or "c_" + uuid.uuid4().hex[:12]
        routed = self._route(conv_id, message, source, user_id=user_id)
        if routed["llm_messages"] is not None:
            reply = self._llm.chat(routed["llm_messages"]).content
        else:
            reply = routed["reply"]
        self._record_exchange(
            conv_id,
            user_id,
            message,
            reply,
            routed["sources"],
            context={
                "direction": routed["direction"],
                "position": routed["position"],
                "intent": routed["intent"],
            },
        )
        return {
            "conversationId": routed["conversationId"],
            "reply": reply,
            "direction": routed["direction"],
            "position": routed["position"],
            "courses": routed["courses"],
            "options": routed["options"],
            "catalogView": routed["catalogView"],
            "leadSaved": routed["leadSaved"],
            "showContactForm": routed["showContactForm"],
            "sources": routed["sources"],
        }

    def chat_stream(
        self,
        conversation_id: str | None,
        message: str,
        source: str,
        user_id: str | None = None,
    ) -> Iterator[dict]:
        """处理一条用户消息，以 SSE 事件流（meta / delta / done / error）返回回复并落库。"""
        conv_id = conversation_id or "c_" + uuid.uuid4().hex[:12]
        try:
            routed = self._route(conv_id, message, source, user_id=user_id)
            yield {
                "type": "meta",
                "conversationId": routed["conversationId"],
                "direction": routed["direction"],
                "position": routed["position"],
                "courses": routed["courses"],
                "options": routed["options"],
                "catalogView": routed["catalogView"],
                "leadSaved": routed["leadSaved"],
                "sources": routed["sources"],
            }
            if routed["llm_messages"] is not None:
                parts: list[str] = []
                for chunk in self._llm.stream(routed["llm_messages"]):
                    parts.append(chunk)
                    yield {"type": "delta", "content": chunk}
                reply = "".join(parts)
            else:
                reply = routed["reply"]
                yield {"type": "delta", "content": reply}
        except Exception:
            logger.exception("sales.chat_stream_failed", conversation_id=conv_id)
            yield {"type": "error", "message": "回复生成失败，请稍后重试"}
            return
        self._record_exchange(
            conv_id,
            user_id,
            message,
            reply,
            routed["sources"],
            context={
                "direction": routed["direction"],
                "position": routed["position"],
                "intent": routed["intent"],
            },
        )
        yield {"type": "done"}

    def list_conversations(
        self, user_id: str | None = None, limit: int = 10, offset: int = 0
    ) -> dict:
        if self._conversation_record is None:
            return {"items": [], "total": 0}
        return self._conversation_record.list_conversations(user_id, limit, offset)

    def list_messages(
        self, conversation_id: str, limit: int = 50, offset: int = 0
    ) -> dict:
        if self._conversation_record is None:
            return {"items": [], "total": 0}
        return self._conversation_record.list_messages(conversation_id, limit, offset)

    def delete_conversation(
        self, conversation_id: str, user_id: str | None = None
    ) -> dict:
        if self._conversation_record is None:
            return {"deleted": 0}
        return {"deleted": self._conversation_record.delete_conversation(conversation_id, user_id)}

    def list_leads(self, limit: int = 50, offset: int = 0) -> dict:
        """分页查询已落库的意向客户线索。"""
        return self._repo.list_leads(limit=limit, offset=offset)

    def list_courses(
        self, subject_id: str = "", subject_parent_id: str = ""
    ) -> list[dict]:
        """按全量（均空）/ 一级（仅 parent）/ 二级（二者均非空）查询平台课程列表。"""
        if self._catalog is None:
            return []
        try:
            infos = self._catalog.get_courses(subject_id, subject_parent_id)
        except Exception:
            logger.warning("sales.list_courses_failed", exc_info=True)
            return []
        return [self._course_to_dict(c) for c in infos]

    def _record_exchange(
        self,
        conversation_id: str,
        user_id: str | None,
        question: str,
        reply: str,
        sources: list[dict],
        context: dict | None = None,
    ) -> None:
        if self._conversation_record is None:
            return
        try:
            self._conversation_record.record_exchange(
                conversation_id=conversation_id,
                user_id=user_id,
                question=question,
                reply=reply,
                sources=sources,
                context=context,
            )
        except Exception:
            logger.warning(
                "sales.conversation_record_failed", conversation_id=conversation_id
            )

    def _route(
        self,
        conv_id: str,
        message: str,
        source: str,
        user_id: str | None = None,
    ) -> dict:
        """识别意图并路由到对应处理，返回生成回复所需的全部信息（不含最终回复文本）。"""
        state = self._memory.get(conv_id) or {}
        intent = self._recognize_intent(message, state)

        courses: list[dict] = []
        options: list[str] = []
        catalog_view: dict | None = None
        lead_saved = False
        sources: list[dict] = []
        reply: str | None = None
        llm_messages: list[dict[str, str]] | None = None
        direction_name = state.get("direction")
        position_name = state.get("position")
        direction_id = state.get("direction_id")
        position_id = state.get("position_id")

        intent_value = intent["intent"]
        if intent_value == "lead_capture":
            direction_name = (
                normalize_direction(intent.get("direction"))
                or state.get("direction")
                or "其他"
            )
            position_name = state.get("position")
            reply, lead_saved = self._handle_lead(
                direction_name,
                position_name,
                message,
                source,
                student_id=user_id,
            )
        elif intent_value == "off_topic":
            # 闲聊/无关话题限制：严禁自由作答，直接礼貌拦截并附四大方向表格拉回规范流程
            tree = self._get_subject_tree()
            reply = OFF_TOPIC_REPLY
            options = [n.name for n in tree]
            catalog_view = self._build_directions_table(tree)
            catalog_view["isGuardrail"] = True
        elif intent_value in ("enrollment_faq", "study_faq"):
            llm_messages, sources = self._faq_messages(message)
            if llm_messages is None:
                reply = FAQ_NO_MATCH_REPLY
        else:
            # course_intro / direction_guide → 三级菜单表格引导（四大方向 → 子菜单细分 → 只读课程表）
            (
                direction_node,
                position_node,
                reply,
                courses,
                options,
                catalog_view,
                llm_messages,
            ) = self._subject_flow(state, intent, message)
            direction_name = direction_node.name if direction_node else None
            position_name = position_node.name if position_node else None
            direction_id = direction_node.id if direction_node else None
            position_id = position_node.id if position_node else None

        self._memory.set(
            conv_id,
            {
                "direction": direction_name,
                "direction_id": direction_id,
                "position": position_name,
                "position_id": position_id,
            },
        )
        show_contact_form = bool(
            (catalog_view and catalog_view.get("level") == "courses")
            or (intent_value == "lead_capture" and not lead_saved)
        )
        return {
            "conversationId": conv_id,
            "intent": intent_value,
            "direction": direction_name,
            "position": position_name,
            "courses": courses,
            "options": options,
            "catalogView": catalog_view,
            "leadSaved": lead_saved,
            "showContactForm": show_contact_form,
            "sources": sources,
            "reply": reply,
            "llm_messages": llm_messages,
        }

    def _subject_flow(
        self, state: dict, intent: dict, message: str
    ) -> tuple[
        SubjectNode | None,
        SubjectNode | None,
        str | None,
        list[dict],
        list[str],
        dict | None,
        list | None,
    ]:
        """三级课程菜单引导：
        - 第一层（未选方向 / 返回四大方向）：按四大方向表格输出；
        - 第二层（选定一级方向，未选子菜单）：按该方向子菜单细分表格输出；
        - 第三层（选定子菜单）：输出该子菜单下的具体课程清单（只读终点层）。
        """
        tree = self._get_subject_tree()
        raw_msg = (message or "").strip()

        # 0) 明确要求返回/查看四大方向总表（如点击「有什么课程推荐？」「返回四大方向」）→ 无条件清空旧状态回到第一层
        explicit_dir_name = normalize_direction(intent.get("direction"))
        explicit_pos_text = (intent.get("position") or "").strip()
        if raw_msg in ("有什么课程推荐？", "有什么课程推荐", "返回四大方向", "四大方向") or (
            not explicit_dir_name
            and not explicit_pos_text
            and _is_course_intro_utterance(raw_msg)
            and not _wants_all_catalog(raw_msg)
            and self._resolve_subproject_globally(intent, raw_msg, tree) is None
        ):
            return (
                None,
                None,
                self._directions_prompt(tree),
                [],
                [n.name for n in tree],
                self._build_directions_table(tree),
                None,
            )

        # 1) 用户明确说「全部课程 / 查看全部课程」且未指定单一方向 → 查全平台课程表
        if not explicit_dir_name and not explicit_pos_text and _wants_all_catalog(raw_msg):
            if not state.get("direction_id") or "全部课程" in raw_msg or "所有课程" in raw_msg:
                courses = self._fetch_all_courses()
                dir_opts = [n.name for n in tree]
                if not courses:
                    return (
                        None,
                        None,
                        self._directions_prompt(tree),
                        [],
                        dir_opts,
                        self._build_directions_table(tree),
                        None,
                    )
                llm_messages = self._build_course_intro_messages(courses)
                return (
                    None,
                    None,
                    None,
                    courses,
                    dir_opts,
                    self._build_courses_table(None, None, courses),
                    llm_messages,
                )

        # 2) 单课点名咨询（仅在明确点名某门《课程名》时生效）
        single_course = self._match_single_course_by_title(raw_msg)
        if single_course is not None:
            llm_messages = [
                {"role": "system", "content": _SINGLE_COURSE_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"【用户咨询】{raw_msg}\n\n"
                        f"【课程资讯】{json.dumps(single_course, ensure_ascii=False)}"
                    ),
                },
            ]
            return None, None, None, [], [n.name for n in tree], None, llm_messages

        # 3) 解析一级方向与二级子菜单（支持不提一级直接点名子菜单）
        direction_node, direction_explicit = self._resolve_direction(state, intent, tree)
        position_node: SubjectNode | None = None
        # 先按文本精确匹配二级子菜单，且不受「方向是否由 LLM 明确给出」影响：
        # 前端点课程表格里的子菜单时，整句话就是一个子菜单名（如「数据库与JDBC」），
        # 而 LLM 往往把其中的「数据库」判成一级方向，导致跳过子菜单匹配、
        # 一直停在第二层——用户点一次就得到同一张表，看起来像在循环。
        sub_match = self._resolve_subproject_globally(
            intent, raw_msg, tree, exact_only=direction_explicit
        )
        if sub_match is not None:
            direction_node, position_node = sub_match
            direction_explicit = True

        if position_node is None:
            position_node = self._resolve_position(
                state,
                intent,
                direction_node,
                direction_explicit=direction_explicit,
                prev_direction_id=state.get("direction_id"),
            )

        # 第一层：未确定方向 → 返回四大方向表格
        if direction_node is None:
            return (
                None,
                None,
                self._directions_prompt(tree),
                [],
                [n.name for n in tree],
                self._build_directions_table(tree),
                None,
            )

        # 第二层：已确定一级方向、尚未选择子菜单
        if position_node is None:
            if _wants_all_in_direction(raw_msg) or not direction_node.children:
                courses = self._fetch_courses_for_direction(direction_node)
                if not courses:
                    return (
                        direction_node,
                        None,
                        NO_COURSE_REPLY,
                        [],
                        [c.name for c in direction_node.children],
                        self._build_subprojects_table(direction_node),
                        None,
                    )
                llm_messages = self._build_course_intro_messages(courses)
                return (
                    direction_node,
                    None,
                    None,
                    courses,
                    [c.name for c in direction_node.children],
                    self._build_courses_table(direction_node, None, courses),
                    llm_messages,
                )
            return (
                direction_node,
                None,
                self._positions_prompt(direction_node),
                [],
                [c.name for c in direction_node.children],
                self._build_subprojects_table(direction_node),
                None,
            )

        # 第三层：已确定二级子菜单 → 输出该子菜单下的具体课程清单（终点层，不可再下钻）
        courses = self._fetch_courses(direction_node, position_node)
        if not courses:
            return (
                direction_node,
                position_node,
                NO_COURSE_REPLY,
                [],
                [c.name for c in direction_node.children],
                self._build_courses_table(direction_node, position_node, []),
                None,
            )
        llm_messages = self._build_course_intro_messages(courses)
        return (
            direction_node,
            position_node,
            None,
            courses,
            [],
            self._build_courses_table(direction_node, position_node, courses),
            llm_messages,
        )

    def _get_subject_counts(self) -> tuple[dict[str, int], dict[str, int]]:
        counter = getattr(self._catalog, "count_courses_by_subject", None)
        if callable(counter):
            try:
                return counter()
            except Exception:
                logger.warning("sales.subject_counts_failed", exc_info=True)
        return {}, {}

    def _build_directions_table(self, tree: list[SubjectNode]) -> dict:
        dir_counts, _ = self._get_subject_counts()
        rows = []
        for node in tree:
            rows.append(
                {
                    "id": node.id,
                    "name": node.name,
                    "subSummary": "、".join(c.name for c in node.children) if node.children else "综合课程",
                    "subCount": len(node.children),
                    "courseCount": dir_counts.get(node.id) if dir_counts else None,
                }
            )
        return {
            "level": "directions",
            "title": "四大核心课程方向",
            "rows": rows,
        }

    def _build_subprojects_table(self, direction_node: SubjectNode) -> dict:
        _, sub_counts = self._get_subject_counts()
        rows = []
        for child in direction_node.children:
            rows.append(
                {
                    "id": child.id,
                    "name": child.name,
                    "courseCount": sub_counts.get(child.id, 0) if sub_counts else None,
                }
            )
        return {
            "level": "subprojects",
            "direction": direction_node.name,
            "title": f"「{direction_node.name}」细分方向",
            "rows": rows,
        }

    def _build_courses_table(
        self,
        direction_node: SubjectNode | None,
        position_node: SubjectNode | None,
        courses: list[dict],
    ) -> dict:
        rows = []
        for idx, c in enumerate(courses, start=1):
            raw_desc = html.unescape(c.get("description") or "")
            desc = re.sub(r"\s+", " ", raw_desc).strip()
            summary = desc[:95] + ("…" if len(desc) > 95 else "") if desc else "涵盖该方向核心知识点与实战内容"
            duration_secs = int(round(float(c.get("duration") or 0)))
            rows.append(
                {
                    "index": idx,
                    "courseId": c.get("courseId", ""),
                    "name": c.get("name", ""),
                    "cover": c.get("cover", ""),
                    "durationSeconds": duration_secs,
                    "durationText": _format_duration_text(duration_secs),
                    "summary": summary,
                }
            )
        title_parts = [p for p in (direction_node.name if direction_node else None, position_node.name if position_node else None) if p]
        title = f"「{' · '.join(title_parts)}」课程清单" if title_parts else "全部课程清单"
        return {
            "level": "courses",
            "direction": direction_node.name if direction_node else None,
            "position": position_node.name if position_node else None,
            "title": title,
            "rows": rows,
        }

    def _resolve_subproject_globally(
        self,
        intent: dict,
        message: str,
        tree: list[SubjectNode],
        *,
        exact_only: bool = False,
    ) -> tuple[SubjectNode, SubjectNode] | None:
        """在整个分类树的二级子项目中直接匹配（支持用户不提一级方向直接问子项目名）。"""
        # 用户原话优先：点表格里的子菜单时原话就是一个精确的子菜单名，
        # 比 LLM 归一化过的 position 更可靠。
        candidates = [message, intent.get("position")]
        for text in candidates:
            if not text or not isinstance(text, str):
                continue
            hits: list[tuple[SubjectNode, SubjectNode]] = []
            for parent in tree:
                child = (
                    find_child_exact(text, parent.children)
                    if exact_only
                    else find_child(text, parent.children)
                )
                if child is not None:
                    hits.append((parent, child))
            if len(hits) == 1:
                return hits[0]
        return None

    def _build_course_intro_messages(self, courses: list[dict]) -> list[dict[str, str]]:
        """构造课程介绍 LLM 消息；课程较多时精简单条描述，保证全覆盖且响应迅速。"""
        if len(courses) > 8:
            payload = [
                {
                    "courseId": c["courseId"],
                    "name": c["name"],
                    "description": (c.get("description") or "")[:100],
                }
                for c in courses
            ]
        else:
            payload = courses
        return [
            {"role": "system", "content": _COURSE_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ]

    def _resolve_direction(
        self, state: dict, intent: dict, tree: list[SubjectNode]
    ) -> tuple[SubjectNode | None, bool]:
        """解析一级分类：本轮显式提及优先（支持切换方向），未提及再回退会话记忆。"""
        name = normalize_direction(intent.get("direction"))
        if name:
            for node in tree:
                if node.name == name:
                    return node, True
        if state.get("direction_id"):
            node = _find_node(tree, state["direction_id"])
            if node:
                return node, False
        return None, False

    def _resolve_position(
        self,
        state: dict,
        intent: dict,
        direction_node: SubjectNode | None,
        *,
        direction_explicit: bool,
        prev_direction_id: str | None,
    ) -> SubjectNode | None:
        """解析二级分类：本轮显式岗位优先；切换/重提大方向时清空旧岗位记忆。"""
        if direction_node is None:
            return None
        pos_text = intent.get("position")
        if pos_text:
            matched = find_child(pos_text, direction_node.children)
            if matched is not None:
                return matched
        # 若切换了方向，或本轮重新询问大方向且未指定细分岗位，不继承旧岗位
        if direction_node.id != prev_direction_id or direction_explicit:
            return None
        if state.get("position_id"):
            for child in direction_node.children:
                if child.id == state["position_id"]:
                    return child
        return None

    def _get_subject_tree(self) -> list[SubjectNode]:
        """获取分类树（成功才缓存；接口异常时临时返回内置兜底，不永久锁定失败状态）。"""
        if self._tree_cache is not None:
            return self._tree_cache
        if self._catalog is not None:
            try:
                tree = self._catalog.get_subject_tree()
                self._tree_cache = tree
                return tree
            except Exception:
                logger.warning("sales.subject_tree_fetch_failed", exc_info=True)
                return list(DEFAULT_SUBJECTS)
        return list(DEFAULT_SUBJECTS)

    def _fetch_courses(
        self, direction_node: SubjectNode, position_node: SubjectNode
    ) -> list[dict]:
        """按二级+一级 id 查课程列表，失败返回空。"""
        if self._catalog is None:
            return []
        try:
            infos = self._catalog.get_courses(position_node.id, direction_node.id)
        except Exception:
            return []
        return [self._course_to_dict(c) for c in infos]

    def _match_single_course_by_title(self, message: str) -> dict | None:
        """若用户消息明确点名某门具体课程（如《xxx》或咨询单课详情/开通），从本地课程表命中该门课。"""
        if self._catalog is None or not message or len(message.strip()) < 4:
            return None
        raw = message.strip()
        if not any(marker in raw for marker in ("《", "》", "这门课", "开通", "详情")):
            return None
        msg_lower = raw.lower()
        all_courses = self._fetch_all_courses()
        if not all_courses:
            return None
        matches = [
            c
            for c in all_courses
            if c.get("name") and len(c["name"].strip()) >= 4 and c["name"].strip().lower() in msg_lower
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            matches.sort(key=lambda x: len(x["name"]), reverse=True)
            return matches[0]
        return None

    def _fetch_all_courses(self) -> list[dict]:
        """查询平台全部前台课程（与前端「全部课程 -> 全部」一致），失败返回空。"""
        if self._catalog is None:
            return []
        try:
            infos = self._catalog.get_courses("", "")
        except Exception:
            return []
        return [self._course_to_dict(c) for c in infos]

    def _fetch_courses_for_direction(self, direction_node: SubjectNode) -> list[dict]:
        """查询整个一级方向下的全部课程（含所有子项目），失败返回空。"""
        if self._catalog is None:
            return []
        try:
            infos = self._catalog.get_courses("", direction_node.id)
        except Exception:
            return []
        return [self._course_to_dict(c) for c in infos]

    def _course_to_dict(self, c: CourseInfo) -> dict:
        return {
            "courseId": c.id,
            "name": c.title,
            "duration": c.duration,
            "cover": c.cover,
            "description": c.description,
        }

    def _directions_prompt(self, tree: list[SubjectNode]) -> str:
        names = "、".join(n.name for n in tree)
        return (
            f"大码头学院目前开设四大核心课程方向：{names}。点击下方任意方向可查看对应细分方向；"
            "如果还不确定方向，也可以直接留下联系方式（电话/微信）找老师一对一咨询。"
        )

    def _positions_prompt(self, direction_node: SubjectNode) -> str:
        names = "、".join(c.name for c in direction_node.children)
        return f"「{direction_node.name}」下包含以下细分方向：{names}。点击下方子菜单可查看具体课程清单。"

    def _recognize_intent(self, message: str, state: dict) -> dict:
        """调用 LLM 识别用户意图（含闲聊拦截与非规范留资识别），并抽取方向与岗位。"""
        default = {
            "intent": "direction_guide",
            "has_contact": False,
            "direction": None,
            "position": None,
        }
        messages = [{"role": "system", "content": _INTENT_SYSTEM_PROMPT}]
        context_parts = []
        if state.get("direction"):
            context_parts.append(f"已识别方向: {state.get('direction')}")
        if state.get("position"):
            context_parts.append(f"岗位: {state.get('position')}")
        if context_parts:
            messages.append({"role": "system", "content": " / ".join(context_parts)})
        messages.append({"role": "user", "content": message})
        data = self._call_llm_json(messages, default)
        intent = data.get("intent")
        if intent not in _VALID_INTENTS:
            intent = "direction_guide"
        # 只要 LLM 判断用户疑似留下了联系方式（含非规范表达），或用户明确询问怎么联系，统一转入留资链路
        if bool(data.get("has_contact")) or _is_contact_inquiry(message):
            intent = "lead_capture"
        # 纠正：课程介绍类表述被 LLM 误判为 FAQ 时，拉回 course_intro 以走课程目录查询
        if intent in ("enrollment_faq", "study_faq") and _is_course_intro_utterance(message):
            intent = "course_intro"
        position = _strip_hallucinated_ai_position(data.get("position"), message)
        return {
            "intent": intent,
            "has_contact": bool(data.get("has_contact")),
            "direction": data.get("direction"),
            "position": position,
        }

    def _handle_lead(
        self,
        direction: str,
        position: str | None,
        message: str,
        source: str,
        student_id: str | None = None,
    ) -> tuple[str, bool]:
        """处理留资：由 LLM 判断并抽取（含非规范表达归一化）联系方式，落库 lead 表并触发 VIP 上报。"""
        data = self._call_llm_json(
            [
                {"role": "system", "content": _CONTACT_SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ],
            {"has_contact": False, "contact": "", "remark": ""},
        )
        raw_contact = data.get("contact")
        contact = str(raw_contact).strip() if raw_contact is not None else ""
        if data.get("has_contact") is False and not contact:
            return LEAD_ASK_CONTACT_REPLY, False
        if not contact:
            return LEAD_ASK_CONTACT_REPLY, False
        remark = str(data.get("remark")).strip() if data.get("remark") else None
        lead = self._repo.save_lead(
            contact,
            direction,
            position,
            remark,
            source,
            student_id=student_id,
        )
        self._vip_report.report_vip(lead)
        return LEAD_SAVED_REPLY, True

    def _faq_messages(self, message: str) -> tuple[list[dict[str, str]] | None, list[dict]]:
        """检索知识库并构建 FAQ 的 LLM 消息。"""
        try:
            hits = self._kb.search(message, top_k=self._faq_top_k)
        except Exception:
            return None, []
        hits = [h for h in hits if h.score >= FAQ_MIN_SCORE]
        if not hits:
            return None, []
        context = "\n\n".join(f"[{i}] {h.content}" for i, h in enumerate(hits, start=1))
        messages = [
            {"role": "system", "content": FAQ_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"【知识库内容】\n{context}\n\n"
                    f"【用户问题】\n{message}\n\n"
                    "请根据知识库内容回答用户问题。"
                ),
            },
        ]
        sources = [
            {"question": h.question, "content": h.content, "score": h.score}
            for h in hits
        ]
        return messages, sources

    def _call_llm_json(self, messages: list[dict[str, str]], default: dict) -> dict:
        """调用 LLM 并解析 JSON 输出，最多重试一次（复用共享 json_helper）。"""
        return call_llm_json_dict(self._llm, messages, default, retries=1)
