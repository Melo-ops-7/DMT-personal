"""岗位→课程路径内存知识库（实现 `PathKnowledgePort`）。"""

from contexts.course_assistant.domain.path import PathStep

DEFAULT_PATHS: dict[str, list[PathStep]] = {
    "Java 开发岗": [
        PathStep("java_basic", ["java_basic_c1", "java_basic_c2"], is_foundation=True),
        PathStep("javaee_core", ["javaee_core_c1", "javaee_core_c2"], is_foundation=False),
        PathStep("spring_cloud_arch", ["spring_cloud_arch_c1"], is_foundation=False),
    ],
    "大模型算法岗": [
        PathStep("ai_math_py", ["ai_math_py_c1"], is_foundation=True),
        PathStep("transformer_core", ["transformer_core_c1", "transformer_core_c2"], is_foundation=False),
        PathStep("llm_pretrain_sft", ["llm_pretrain_sft_c1"], is_foundation=False),
    ],
    "大模型应用开发岗": [
        PathStep("ai_py_basic", ["ai_py_basic_c1"], is_foundation=True),
        PathStep("llm_foundation", ["llm_foundation_c1"], is_foundation=False),
        PathStep("llm_app_dev", ["llm_app_dev_c1", "llm_app_dev_c2"], is_foundation=False),
    ],
}

DEFAULT_COURSE_TITLES: dict[str, str] = {
    "java_basic": "Java 核心语法与面向对象基础",
    "javaee_core": "JavaEE 与企业级后端开发",
    "spring_cloud_arch": "微服务框架与系统架构设计",
    "ai_math_py": "Python 编程与深度学习基础",
    "transformer_core": "Transformer 与大模型原理精讲",
    "llm_pretrain_sft": "大模型微调、对齐与国产算力实践",
    "ai_py_basic": "Python 与大模型工程入门",
    "llm_foundation": "Prompt 工程与 RAG 检索增强实战",
    "llm_app_dev": "企业级多智能体（Agent）应用开发",
}


class InMemoryPathKnowledge:
    """基于内存策划路径表的 `PathKnowledgePort` 实现。"""

    def __init__(self, paths: dict[str, list[PathStep]] | None = None) -> None:
        self._paths = paths if paths is not None else DEFAULT_PATHS

    def get_path(self, position: str) -> list[PathStep]:
        return list(self._paths.get(position, []))
