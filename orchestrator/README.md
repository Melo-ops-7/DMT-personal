# orchestrator（总控意图路由 Agent）

面向全平台多智能体统一入口的**总控调度层**：负责识别自然语言请求意图，将消息路由到最匹配的业务上下文 Agent 执行，并提供平台 Agent 列表与隔离工具清单的自省查询。

## 职责

- **三层意图路由**：显式 `targetContext` 指定 → 确定性关键词/上下文参数规则 → LLM 意图分类（失败兜底默认上下文）
- **多智能体统一分派**：通过 `shared.infrastructure.agent.AgentPort` 与 `AgentRegistry` 调度全部 7 个领域 Agent，不直接耦合各领域实现细节
- **能力与工具自省**：通过 `AgentRegistry` 与 `ToolRegistry` 暴露全部模块 Agent 与按上下文隔离的工具目录
- **流式协同**：统一转发子 Agent 的 SSE 事件流（在 `meta` 中附加 `routedTo` 路由信息）

## 分层结构

```
orchestrator/
├── agent.py                  # OrchestratorAgent（总控意图路由智能体）
└── interface/
    ├── schemas.py            # OrchestratorChatRequest
    ├── dependencies.py       # build_agent_registry / get_orchestrator_agent
    └── routes.py             # /api/v1/agent/* 路由
```

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/agent/list` | 列出总控与全部 7 个模块 Agent 元数据 |
| GET | `/api/v1/agent/tools` | 列出按上下文隔离注册的工具清单 |
| POST | `/api/v1/agent/chat` | 统一多智能体对话入口（自动意图路由） |
| POST | `/api/v1/agent/chat/stream` | 统一多智能体 SSE 流式入口 |

## 依赖

- `orchestrator/agent.py` 仅依赖 `shared`（`AgentPort` / `AgentRegistry` / `ToolRegistry` / `LLMPort`）
- `orchestrator/interface/dependencies.py` 作为装配入口注入各业务上下文的 Agent 实例
