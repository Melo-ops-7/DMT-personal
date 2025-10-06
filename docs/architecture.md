# 大码头 · 教育智能体平台 — 架构说明

> 本文档描述当前代码库的架构、多智能体体系、外部平台集成与领域之间的依赖关系。
> 各领域的详细说明见 `contexts/<name>/README.md` 与 `orchestrator/README.md`。

## 1. 概述

平台是一个**后端 AI 智能体中台**，覆盖「售前获客 → 课程规划与督学 → 课后答疑 → 自主练习（出题/批改） → 学情分析」全链路。采用 **DDD（限界上下文）+ 端口与适配器（Ports & Adapters）+ 每模块独立 Agent** 架构，模块化单体起步，免登录认证直连外部教育平台接口（`mbz-edu.cn`）。

**技术栈**：Python 3.13 / FastAPI / SQLAlchemy 2.x / Pydantic v2 / DeepSeek & Qwen（可注入 Mock）/ httpx / SQLite（默认，可切 MySQL）/ Milvus（可优雅降级本地检索）

## 2. 分层与多智能体架构

上下文内部**按需采用 2~4 层**：标准上下文四层齐全；生产者上下文（`exam_paper_generation`、`exam_grading`）只有 `domain + infrastructure` 两层。**每个业务上下文与总控层都拥有独立的 Agent（实现 `AgentPort`）**：

```mermaid
graph TB
    subgraph orch["orchestrator 总控路由层"]
        OA["OrchestratorAgent<br/>三层意图路由（显式/规则/LLM）"]
        AR["AgentRegistry<br/>模块 Agent 注册中心"]
    end

    subgraph ctx["标准业务上下文（四层）"]
        I["interface 接口层<br/>REST 路由 / schemas / 依赖装配"]
        A["application 应用层<br/>Service 编排 + 模块 Agent"]
        D["domain 领域层<br/>业务规则 + 端口(Protocol)"]
        IN["infrastructure 基础设施层<br/>端口适配器 / 仓储 / 外部 HTTP"]
    end

    OA --> AR
    I --> A
    I --> IN
    A --> D
    IN --> D
```

**依赖规则**（由 `.importlinter` 强制执行）：

- `shared` 不依赖 `contexts` / `orchestrator` / `api`
- 叶子上下文（`sales_assistant` / `teaching_assistant` / `course_assistant` / `learning_analytics` / `self_practice`）互相独立
- 生产者上下文（`exam_paper_generation` / `exam_grading`）只允许依赖 `self_practice.domain.ports` 与 `shared`

## 3. 顶层模块

```
ai-assistant-platform/
├── api/                     # FastAPI 外壳：create_app、路由挂载、异常处理、健康检查
├── contexts/                # 7 个限界上下文（每个模块配独立 Agent）
├── orchestrator/            # 总控意图路由层（OrchestratorAgent + /api/v1/agent/*）
├── shared/                  # 共享基础设施（纯技术能力）
│   ├── common/              #   exception（统一异常/错误码）、util
│   └── infrastructure/      #   agent、config、db、external(mbz)、llm(+json_helper)、memory、observability、tool_registry、vector_store、web
└── docs/                    # 规格 / 计划 / 本文档
```

### shared 基础设施清单

| 模块 | 职责 |
|------|------|
| `agent` | `AgentPort`、`AgentRequest`、`AgentResponse`、`BaseModuleAgent`、`AgentRegistry` |
| `config` | 环境配置（`get_settings`，支持 DeepSeek / Qwen / OpenAI 兼容 / Fake，及 `mbz-edu.cn` 配置） |
| `db` | `Base` / `utcnow`、session（自动创建 SQLite 目录）、ORM 模型、`ConversationMessageRepository` |
| `external` | `HttpMbzClient`（直连 `mbz-edu.cn` 课程分类、全量/一二级课程、已购课程、学员信息） |
| `llm` | `LLMPort` 协议、OpenAI 兼容适配器、`FakeLLMAdapter`、`get_llm`、`json_helper`（围栏剥离+重试） |
| `memory` | `MemoryPort` 协议 + `InMemoryStore`（TTL 会话状态） |
| `observability` | structlog 日志、traceId 中间件 |
| `tool_registry` | `ToolRegistry`（按 context 命名空间隔离，各模块 Agent 统一注册工具） |
| `vector_store` | 共享 `MilvusStore` 与 `build_milvus_collection`（dense / hybrid） |
| `web` | 统一响应 `ApiResponse` + `ok()` |

## 4. 模块与 Agent 清单（7 业务模块 + 1 总控）

| 模块 | Agent 类 | 定位 | 分层 | 对外 API |
|------|----------|------|------|---------|
| `orchestrator` | `OrchestratorAgent` | 总控路由：多智能体调度与能力自省 | 路由 + 接口 | `/api/v1/agent/*` |
| `sales_assistant` | `SalesAgent` | 营销 Agent：引导/课程/FAQ/留资/会话落库 | 4 层 | `/api/v1/sales/*` |
| `teaching_assistant` | `TeachingAgent` | 助教 Agent：答疑 RAG（含本地降级）/会话记录 | 4 层 | `/api/v1/teaching/*` |
| `course_assistant` | `CourseAgent` | 课程 Agent：学习计划/重规划/督学/已购与目录 | 4 层 | `/api/v1/course/*` |
| `learning_analytics` | `LearningAnalyticsAgent` | 学情分析 Agent：画像/趋势/薄弱点/外部统计 | 4 层 | `/api/v1/analytics/*` |
| `self_practice` | `SelfPracticeAgent` | 自主练习 Agent：**编排者**：练习/考试闭环 | 4 层 | `/api/v1/practice/*` |
| `exam_paper_generation` | `ExamPaperGenerationAgent` | 出题 Agent：生产者：切片/清洗/题量/挖空/出题 | 2 层 | 由总控/练习调用 |
| `exam_grading` | `ExamGradingAgent` | 评价 Agent：生产者：确定性判分/Rubric+LLM 批改 | 2 层 | 由总控/练习调用 |

## 5. 外部教育平台直连（免登录认证）

平台自身不设登录认证拦截，按调用方可选透传 `token` 请求头或 `gj_token` Cookie（亦可在 `.env` 配默认 token）直连 `https://www.mbz-edu.cn`：

- `GET /eduservice/subject/getAllSubject` → 学科分类树（`sales_assistant`）
- `POST /eduservice/coursefront/getFrontCourseList/{page}/{limit}/undefined` → 全量 `{}` / 一级 `{subjectId:"", subjectParentId}` / 二级课程（`sales_assistant`、`course_assistant`）
- `POST /eduservice/coursefront/getUsersCourseList/{page}/{limit}` → 已购课程列表（`course_assistant`、`learning_analytics`）
- `GET /educenter/member/getMemberInfo` → 学员学习时长、进度、VIP 与排名（`learning_analytics`、`course_assistant`）
- `GET /educenter/member/loginCredentials` → 外部 token 校验辅助
