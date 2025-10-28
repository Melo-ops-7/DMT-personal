# sales_assistant（智能营销 / 智能客服）

面向**售前获客**场景的营销 Agent：识别用户学习意向（方向/岗位）、推荐课程、回答 FAQ、并在适当时机留取线索（联系方式）。

## 职责

- 意图识别：将用户消息归为 `direction_guide | course_intro | enrollment_faq | study_faq | lead_capture` 五类之一
- 方向/岗位归一化：把口语化描述映射到真实学科/岗位分类树
- 课程推荐：对接外部课程接口（支持全量 / 一级方向 / 二级分类）并用 LLM 组织推荐话术
- FAQ 咨询：BGE-M3 / DashScope + Milvus 语义检索（含分数阈值过滤与低置信度兜底）
- 线索留资：从消息中抽取联系方式，落库 `Lead` 并上报 VIP 线索
- 会话记录（FR-006）：问答双条落库 `conversation_message(source="sales")`，支持分页列表与删除
- `SalesAgent`：封装为统一 `AgentPort` 并向 `ToolRegistry("sales_assistant")` 注册工具

## 分层结构

```
contexts/sales_assistant/
├── domain/
│   ├── catalog.py      # SubjectNode / CourseInfo / DEFAULT_SUBJECTS
│   ├── directions.py   # 方向/岗位归一化
│   ├── faq.py          # FaqHit / 阈值与系统提示词
│   └── ports.py        # VipReportPort / KnowledgeBasePort / CourseCatalogPort / SalesConversationPort
├── application/
│   ├── service.py      # SalesChatService（会话编排）
│   └── agent.py        # SalesAgent（AgentPort 实现 + 工具注册）
├── infrastructure/
│   ├── course_catalog.py       # MbCourseCatalog（对接 getAllSubject / getFrontCourseList）
│   ├── knowledge_base.py       # MilvusKnowledgeBase（复用 shared MilvusStore）
│   ├── build_knowledge_base.py # 离线建库脚本
│   ├── repository.py           # SalesRepository / SalesConversationRepository
│   └── vip_report.py           # VipReportPort 适配器
└── interface/
    ├── routes.py       # REST 路由
    ├── schemas.py      # 请求模型
    └── dependencies.py # 依赖装配
```

## 端口

- **定义（对外提供）**：`VipReportPort`、`KnowledgeBasePort`、`CourseCatalogPort`、`SalesConversationPort`
- **消费（依赖）**：`LLMPort`、`MemoryPort`

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/sales/chat` | 营销会话入口，返回回复 + 方向/岗位/课程/留资/溯源 |
| POST | `/api/v1/sales/chat/stream` | SSE 流式营销对话 |
| POST | `/api/v1/sales/agent` | 营销 Agent 对话入口 |
| GET | `/api/v1/sales/courses` | 查询平台课程目录（全量 / 一级 / 二级） |
| GET | `/api/v1/sales/conversations` | 销售会话历史列表 |
| GET | `/api/v1/sales/conversations/{conversationId}` | 销售会话消息列表 |
| DELETE | `/api/v1/sales/conversations/{conversationId}` | 删除销售会话 |

## 依赖

- 仅依赖 `shared`（LLM、Memory、DB 模型、统一响应）
- 与其他 context 无依赖（`contexts-leaf-independent` 契约）
