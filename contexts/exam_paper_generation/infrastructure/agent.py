"""智能出题 Agent（ExamPaperGenerationAgent）。

把出题生产者能力封装为标准 `AgentPort`，向 `ToolRegistry("exam_paper_generation")`
注册题量规划、按视频出题、文档直读出题与章节考试出题四个工具。
"""

from dataclasses import asdict
from typing import Any

from contexts.exam_paper_generation.infrastructure.adapter import (
    QuestionGenerationAdapter,
)
from shared.infrastructure.agent.base import (
    AgentRequest,
    AgentResponse,
    BaseModuleAgent,
)
from shared.infrastructure.tool_registry.registry import ToolRegistry


class ExamPaperGenerationAgent(BaseModuleAgent):
    """智能出题生产者 Agent。"""

    def __init__(
        self,
        adapter: QuestionGenerationAdapter,
        registry: ToolRegistry | None = None,
    ) -> None:
        super().__init__(
            name="exam_paper_generation_agent",
            display_name="智能出题 Agent",
            context="exam_paper_generation",
            description="负责按视频锚点切片、课程文档直读或章节摘要融合生成标准化题卷，并用确定性规则规划题量、分配题型与代码挖空。",
            capabilities=(
                "视频时长题量规划",
                "视频锚点切片出题",
                "文档直读清洗出题",
                "章节考试固定组卷",
                "确定性代码挖空",
            ),
            registry=registry,
        )
        self._adapter = adapter
        self._register_tools()

    def _register_tools(self) -> None:
        self.register_tool(
            "plan_question_counts",
            self._adapter.plan_counts,
            description="按视频时长计算每个视频的默认出题数",
        )
        self.register_tool(
            "generate_by_video",
            self._adapter.generate_by_video,
            description="按单个视频锚点切片内容生成指定数量题目",
        )
        self.register_tool(
            "generate_from_document",
            self._adapter.generate_from_document,
            description="从课程 Markdown 文档清洗并直读出题",
        )
        self.register_tool(
            "generate_chapter_exam",
            self._adapter.generate_chapter_exam,
            description="按固定 20/5/1/1 题型规格生成章节考试试卷",
        )

    def handle(self, request: AgentRequest) -> AgentResponse:
        tool_calls: list[dict[str, Any]] = []
        meta = request.metadata or {}
        mode = str(meta.get("mode") or "")

        if mode == "chapter_exam" or "章节考试" in request.message:
            doc = str(meta.get("courseDocument") or request.message)
            questions = self.call_tool(
                "generate_chapter_exam", tool_calls=tool_calls, course_document=doc
            )
        elif meta.get("videoId"):
            vid = str(meta["videoId"])
            count = int(meta.get("count") or 5)
            questions = self.call_tool(
                "generate_by_video",
                tool_calls=tool_calls,
                video_id=vid,
                count=count,
            )
        else:
            doc = str(meta.get("courseDocument") or request.message)
            questions = self.call_tool(
                "generate_from_document", tool_calls=tool_calls, course_document=doc
            )

        serialized = [asdict(q) for q in questions]
        reply = (
            f"已成功生成 {len(serialized)} 道题目。"
            if serialized
            else "未能生成有效题目，请检查输入的课程内容或视频标注。"
        )
        return AgentResponse(
            agent_name=self._name,
            reply=reply,
            data={"questions": serialized},
            conversation_id=request.conversation_id,
            tool_calls=tool_calls,
        )
