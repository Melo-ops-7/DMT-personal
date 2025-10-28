"""课程规划与督学 Agent（CourseAgent）。

把 `CourseAssistantService`、`SupervisionService` 与外部课程查询能力封装为统一 `AgentPort`，
并向 `ToolRegistry("course_assistant")` 注册本领域工具。
"""

from typing import Any

from contexts.course_assistant.application.service import (
    CourseAssistantService,
    SupervisionService,
)
from contexts.course_assistant.domain.positions import POSITIONS, normalize_position_name
from shared.infrastructure.agent.base import (
    AgentRequest,
    AgentResponse,
    BaseModuleAgent,
)
from shared.infrastructure.llm.port import LLMPort
from shared.infrastructure.tool_registry.registry import ToolRegistry


class CourseAgent(BaseModuleAgent):
    """课程规划与督学智能体。"""

    def __init__(
        self,
        llm: LLMPort,
        course_service: CourseAssistantService,
        supervision_service: SupervisionService,
        registry: ToolRegistry | None = None,
    ) -> None:
        super().__init__(
            name="course_agent",
            display_name="课程规划与督学 Agent",
            context="course_assistant",
            description="负责岗位学习路径规划、结合学习进度动态重规划、查询已购/全量课程与智能督学提醒。",
            capabilities=(
                "岗位学习路径规划",
                "学习计划动态重规划",
                "已购与平台课程查询",
                "学习停滞智能督学",
            ),
            registry=registry,
        )
        self._llm = llm
        self._course_service = course_service
        self._supervision_service = supervision_service
        self._register_tools()

    def _register_tools(self) -> None:
        self.register_tool(
            "generate_learning_plan",
            self._tool_generate_plan,
            description="按岗位与学员基础生成有序学习计划",
        )
        self.register_tool(
            "replan_learning_path",
            self._tool_replan,
            description="结合已完成课程动态重规划学习路径",
        )
        self.register_tool(
            "check_supervision",
            self._tool_supervision,
            description="扫描学习停滞学员并发送督学提醒",
        )
        self.register_tool(
            "list_front_courses",
            self._tool_list_front_courses,
            description="查询外部平台课程目录（全量/一级/二级分类）",
        )
        self.register_tool(
            "list_purchased_courses",
            self._tool_list_purchased_courses,
            description="查询当前学员已购课程列表",
        )

    def _tool_generate_plan(self, position: str, student_id: str | None = None) -> dict:
        return self._course_service.generate_plan(position, student_id).to_dict()

    def _tool_replan(self, position: str, student_id: str) -> dict:
        return self._course_service.replan(position, student_id).to_dict()

    def _tool_supervision(self) -> list[dict]:
        return self._supervision_service.check_and_notify()

    def _tool_list_front_courses(
        self, subject_id: str = "", subject_parent_id: str = "", page: int = 1, limit: int = 12
    ) -> dict:
        return self._course_service.list_front_courses(
            subject_id=subject_id,
            subject_parent_id=subject_parent_id,
            page=page,
            limit=limit,
        )

    def _tool_list_purchased_courses(
        self, student_id: str | None = None, token: str | None = None
    ) -> dict:
        return self._course_service.list_purchased_courses(student_id=student_id, token=token)

    def handle(self, request: AgentRequest) -> AgentResponse:
        tool_calls: list[dict[str, Any]] = []
        action, params = self._decide_action(request)

        if action == "list_purchased_courses":
            result = self.call_tool(
                "list_purchased_courses",
                tool_calls=tool_calls,
                student_id=request.user_id,
                token=request.token,
            )
            items = result.get("items", [])
            if items:
                names = "、".join(c.get("title", "") for c in items[:5])
                reply = f"你当前共有 {len(items)} 门已购课程：{names}。"
            else:
                reply = "暂未查到你的已购课程（若使用外部平台请携带 token，或先同步购课数据）。"
            return AgentResponse(
                agent_name=self._name,
                reply=reply,
                data=result,
                conversation_id=request.conversation_id,
                tool_calls=tool_calls,
            )

        if action == "list_front_courses":
            result = self.call_tool(
                "list_front_courses",
                tool_calls=tool_calls,
                subject_id=str(params.get("subjectId") or request.metadata.get("subjectId") or ""),
                subject_parent_id=str(
                    params.get("subjectParentId") or request.metadata.get("subjectParentId") or ""
                ),
            )
            items = result.get("items", [])
            names = "、".join(c.get("title", "") for c in items[:5])
            reply = (
                f"平台共查询到 {result.get('total', len(items))} 门课程，部分课程包括：{names}。"
                if items
                else "暂未查询到平台课程列表。"
            )
            return AgentResponse(
                agent_name=self._name,
                reply=reply,
                data=result,
                conversation_id=request.conversation_id,
                tool_calls=tool_calls,
            )

        if action == "check_supervision":
            notifications = self.call_tool("check_supervision", tool_calls=tool_calls)
            reply = (
                f"已完成督学扫描，共触发 {len(notifications)} 条提醒。"
                if notifications
                else "已完成督学扫描，当前所有在学学员学习状态正常。"
            )
            return AgentResponse(
                agent_name=self._name,
                reply=reply,
                data={"notifications": notifications},
                conversation_id=request.conversation_id,
                tool_calls=tool_calls,
            )

        position = (
            normalize_position_name(params.get("position"))
            or normalize_position_name(request.metadata.get("position"))
            or normalize_position_name(request.message)
        )
        if not position:
            return AgentResponse(
                agent_name=self._name,
                reply=f"请告诉我想规划的岗位方向，目前支持：{'、'.join(POSITIONS)}。",
                data={"supportedPositions": list(POSITIONS)},
                conversation_id=request.conversation_id,
                tool_calls=tool_calls,
            )

        if action == "replan_learning_path" and request.user_id:
            plan_dict = self.call_tool(
                "replan_learning_path",
                tool_calls=tool_calls,
                position=position,
                student_id=request.user_id,
            )
            action_label = "动态更新后的学习计划"
        else:
            plan_dict = self.call_tool(
                "generate_learning_plan",
                tool_calls=tool_calls,
                position=position,
                student_id=request.user_id,
            )
            action_label = "学习计划"

        items = plan_dict.get("items", [])
        if items:
            summary = " -> ".join(f"{i + 1}. {it['title']}" for i, it in enumerate(items))
            reply = f"已为你生成「{position}」{action_label}：{summary}"
        else:
            reply = f"「{position}」下的课程你已全部完成！"
        return AgentResponse(
            agent_name=self._name,
            reply=reply,
            data=plan_dict,
            conversation_id=request.conversation_id,
            tool_calls=tool_calls,
        )

    def _decide_action(self, request: AgentRequest) -> tuple[str, dict[str, Any]]:
        msg = (request.message or "").strip()
        if any(k in msg for k in ("督学", "提醒", "催学")):
            return "check_supervision", {}
        if any(k in msg for k in ("已购", "买过", "我的课程")):
            return "list_purchased_courses", {}
        if any(k in msg for k in ("所有课程", "全部课程", "课程列表", "课程目录")):
            return "list_front_courses", {}
        if any(k in msg for k in ("重规划", "更新计划", "刷新计划", "调整计划")):
            return "replan_learning_path", {}
        if normalize_position_name(msg) or request.metadata.get("position"):
            return "generate_learning_plan", {}

        decision = self.choose_action(
            self._llm,
            msg,
            actions={
                "generate_learning_plan": "根据岗位（Java 开发岗/大模型算法岗/大模型应用开发岗）生成学习计划",
                "replan_learning_path": "根据已完成进度更新/重规划学习计划",
                "list_purchased_courses": "查看用户已购买的课程列表",
                "list_front_courses": "查看平台前台课程目录",
                "check_supervision": "执行智能督学检查",
            },
            default_action="generate_learning_plan",
        )
        return decision["action"], decision["params"]
