"""方向/岗位归一化：把用户自由文本匹配到真实课程分类。"""

from contexts.sales_assistant.domain.catalog import SubjectNode

# 一级分类别名 → 真实分类名（顺序即优先级）
_DIRECTION_ALIASES = (
    ("人工智能", ("人工智能", "大模型", "ai", "人工")),
    ("前端开发", ("前端", "web", "网页")),
    ("后端开发", ("后端", "java", "服务端")),
    ("数据库开发", ("数据库", "sql")),
)

# AI 二级（岗位）别名 → 真实岗位名（含旧名「大模型算法岗」兜底）
_POSITION_ALIASES = (
    ("大模型算法开发岗", ("大模型算法开发岗", "大模型算法岗", "算法")),
    ("大模型应用开发岗", ("大模型应用开发岗", "应用")),
    ("大模型公共知识", ("大模型公共知识", "公共")),
)


def normalize_direction(text: str | None) -> str | None:
    """把用户文本归一化到一级分类名；无法匹配返回 None。"""
    if not text or not isinstance(text, str):
        return None
    t = text.strip().lower()
    for canonical, aliases in _DIRECTION_ALIASES:
        if any(a in t for a in aliases):
            return canonical
    return None


def normalize_position(text: str | None) -> str | None:
    """把用户文本归一化到 AI 二级（岗位）名；无法匹配返回 None。"""
    if not text or not isinstance(text, str):
        return None
    t = text.strip().lower()
    for canonical, aliases in _POSITION_ALIASES:
        if any(a in t for a in aliases):
            return canonical
    return None


def find_child(text: str | None, children) -> SubjectNode | None:
    """在二级子分类列表中按名称/别名匹配用户输入，返回唯一命中的节点。

    避免「大模型」「Java」等泛称同时命中多个子分类时盲选第一个导致串台：
    - 完整分类名出现在文本中（如「想学 JavaScript」）优先命中；
    - 文本作为子串包含在分类名中时，仅当唯一命中才返回；
    - 最后走岗位别名兜底（如「大模型算法岗」→「大模型算法开发岗」）。
    """
    if not text or not isinstance(text, str) or not children:
        return None
    t = text.strip().lower()
    if not t:
        return None
    # 1) 精确匹配或完整子分类名出现在文本中
    exact_or_contained = [
        child
        for child in children
        if child.name and (child.name.lower() == t or child.name.lower() in t)
    ]
    if len(exact_or_contained) == 1:
        return exact_or_contained[0]
    # 2) 用户文本是某个子分类名的子串（仅唯一命中才生效，防止「大模型」误命中第一个岗位）
    partial = [
        child for child in children if child.name and t in child.name.lower()
    ]
    if len(partial) == 1:
        return partial[0]
    # 3) 别名兜底（如旧名「大模型算法岗」→「大模型算法开发岗」）
    target = normalize_position(t)
    if target:
        for child in children:
            if child.name == target:
                return child
    return None


def find_child_exact(text: str | None, children) -> SubjectNode | None:
    """严格匹配：只接受完整子分类名（或完整名原样出现在文本里）。

    用于「本轮已明确一级方向」的场景：此时用户说的可能只是「数据库」这类泛称，
    不能因为它是某个子分类名的一部分就跳进第三层课程清单——那会绕过二级菜单。
    """
    if not text or not isinstance(text, str) or not children:
        return None
    t = text.strip().lower()
    if not t:
        return None
    hits = [
        child
        for child in children
        if child.name and (child.name.lower() == t or child.name.lower() in t)
    ]
    if len(hits) == 1:
        return hits[0]
    return None
