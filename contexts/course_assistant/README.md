# course_assistant（课程规划与督学 Agent）

面向**已购课 / VIP 学员**的课程助手上下文：按岗位方向生成个性化学习计划、结合完课进度动态重规划、直连外部教育平台查询前台与已购课程，并在学员学习停滞时触发督学提醒。

## 职责

- 学习路径规划（FR-006）：按岗位方向确定性排出有序课程，依据学员专业背景决定是否跳过前置基础课，LLM 生成每步学习建议（失败兜底）
- 动态重规划（FR-007）：读取已完课进度剔除已完成课程，返回剩余有序计划
- 智能督学（FR-009）：扫描在学学员距上次完课天数（3 天提醒 / 7 天或从未完课升级），通过消息通道发送提醒
- 外部课程直连：对接 `mbz-edu.cn` 前台课程列表（全量 / 一级 / 二级）与已购课程列表（透传外部 token，无登录拦截）
- `CourseAgent`：封装为统一 `AgentPort` 并向 `ToolRegistry("course_assistant")` 注册工具

## 分层结构

```
contexts/course_assistant/
├── domain/
│   ├── path.py         # PathStep / PlanItem / LearningPlan
│   ├── positions.py    # POSITIONS 岗位常量与归一化
│   ├── ports.py        # PathKnowledgePort / ProgressPort / MessageChannelPort / ExternalCoursePort
│   └── supervision.py  # 督学阈值与提醒文案
├── application/
│   ├── service.py      # CourseAssistantService / SupervisionService
│   └── agent.py        # CourseAgent（AgentPort 实现 + 工具注册）
├── infrastructure/
│   ├── path_knowledge.py   # InMemoryPathKnowledge
│   ├── message_channel.py  # StubMessageChannel
│   ├── repository.py       # CourseRepository（读同步缓存表）
│   └── external_catalog.py # MbzExternalCourseAdapter（对接 HttpMbzClient）
└── interface/
    ├── routes.py       # REST 路由
    ├── schemas.py      # 请求模型
    └── dependencies.py # 依赖装配
```

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/course/plan` | 生成岗位学习计划 |
| POST | `/api/v1/course/plan/refresh` | 基于进度动态重规划 |
| POST | `/api/v1/course/supervision/check` | 触发智能督学检查 |
| GET | `/api/v1/course/catalog` | 查询外部平台前台课程（支持全量/一级/二级） |
| GET | `/api/v1/course/purchased` | 查询已购课程（透传外部 token 或本地兜底） |
| POST | `/api/v1/course/agent` | 课程规划与督学 Agent 对话入口 |

## 依赖

- 仅依赖 `shared`（LLM、Agent 基类、ToolRegistry、HttpMbzClient、DB 模型、统一响应）
- 与其他 context 无依赖（`contexts-leaf-independent` 契约）
