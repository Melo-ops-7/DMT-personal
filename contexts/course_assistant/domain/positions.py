"""课程规划支持的岗位方向常量。"""

POSITIONS: tuple[str, ...] = ("Java 开发岗", "大模型算法岗", "大模型应用开发岗")

_POSITION_ALIASES: dict[str, tuple[str, ...]] = {
    "Java 开发岗": ("java", "后端", "java开发"),
    "大模型算法岗": ("算法", "大模型算法", "模型训练"),
    "大模型应用开发岗": ("应用", "大模型应用", "agent", "rag"),
}


def normalize_position_name(text: str | None) -> str | None:
    """将用户输入中的岗位表述归一化到标准岗位名；未命中返回 None。"""
    if not text or not isinstance(text, str):
        return None
    stripped = text.strip()
    if stripped in POSITIONS:
        return stripped
    lowered = stripped.lower()
    for canonical, aliases in _POSITION_ALIASES.items():
        if any(alias in lowered for alias in aliases):
            return canonical
    return None
