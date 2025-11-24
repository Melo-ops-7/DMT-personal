"""出题生产者适配器：实现 `self_practice` 定义的 `QuestionGenerationPort`。

把领域纯函数（题量规划、锚点切片、清洗、确定性挖空）与 LLM 组合起来，
产出领域 `Question` 列表。它是练习闭环的「生产者」，依赖方向只能指向
`shared` + `self_practice.domain.ports`，禁止反向依赖编排者。
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from contexts.exam_paper_generation.domain.allocation import allocate_types
from contexts.exam_paper_generation.domain.anchor import (
    blank_code,
    extract_code_blocks,
    has_code_block,
    slice_content_md,
    split_long_interval,
)
from contexts.exam_paper_generation.domain.clean import clean_markdown
from contexts.exam_paper_generation.domain.count import (
    count_for_duration,
    plan_chapter_exam_counts,
    plan_question_counts,
)
from contexts.self_practice.domain.ports import Question
from shared.infrastructure.db.models.sync_cache import Chapter, Video, VideoAnnotation
from shared.infrastructure.llm.json_helper import (
    call_llm_json_list,
    parse_llm_json_list,
)
from shared.infrastructure.llm.port import LLMPort
from shared.infrastructure.observability.logging import get_logger

logger = get_logger(__name__)

_SCHEMAS = {
    "multi_choice": '{"content": {"stem": str, "options": [str, str, str, str]}, "reference_answer": {"correct": [str]}, "explanation": str}',
    "short_answer": '{"content": {"stem": str}, "reference_answer": {"points": [str]}, "explanation": str}',
    "scenario": '{"content": {"scenario": str, "task": str}, "reference_answer": {"points": [str]}, "explanation": str}',
}

_CODE_FILL_STEM = "请补全以下代码中被挖空的部分。"

_CONCEPT_ONLY_INSTRUCTION = (
    "注意：本题为概念理解类题型，请忽略课程内容中的代码块，只基于文字讲解部分出题。"
)

_MULTI_CHOICE_INSTRUCTION = (
    "不定项选择题要求：正确选项数量不固定（1 个或多个），不要全部只设 1 个正确项；"
    "至少一部分题目的正确项应有 2 个及以上。"
    "content.options 按顺序放 4 个选项文本（不带字母），干扰项应基于学习者常见误区设计；"
    "reference_answer.correct 用选项字母列表表示正确项（如 [\"A\"] 或 [\"A\", \"C\"]）。"
    f"{_CONCEPT_ONLY_INSTRUCTION}"
)

_SHORT_ANSWER_INSTRUCTION = (
    "论述题要求：重点考察对核心概念与原理的理解，reference_answer.points 给出 3–5 条参考答案要点，"
    f"explanation 给出简明解析。{_CONCEPT_ONLY_INSTRUCTION}"
)

_SCENARIO_INSTRUCTION = (
    "场景分析题要求：在 content.scenario 中构造包含明确角色、目标与约束条件的具体工程或业务场景，"
    "在 content.task 中提出需要分析或设计的任务，在 reference_answer.points 与 explanation 中给出参考解题思路。"
    f"{_CONCEPT_ONLY_INSTRUCTION}"
)


def _extract_json_list(content: str) -> list | None:
    """兼容旧调用/单测入口：委托共享 `parse_llm_json_list`。"""
    return parse_llm_json_list(content)


class QuestionGenerationAdapter:
    """出题适配器：依赖 SQLAlchemy Session（查视频/章节/锚点）与 LLM 端口。"""

    def __init__(self, session: Session, llm: LLMPort):
        self._session = session
        self._llm = llm

    def plan_counts(self, video_ids: list[str]) -> dict[str, int]:
        """按视频时长批量规划每个视频的默认题量，返回 `{video_id: 题数}`。"""
        if not video_ids:
            return {}
        rows = self._session.scalars(
            select(Video).where(Video.video_id.in_(video_ids))
        ).all()
        by_id = {v.video_id: v for v in rows}
        counts: dict[str, int] = {}
        for vid in video_ids:
            video = by_id.get(vid)
            if video is None or video.duration_seconds is None:
                continue
            counts[vid] = count_for_duration(video.duration_seconds)
        return counts

    def generate_by_video(self, video_id: str, count: int) -> list[Question]:
        """按单个视频出题：取锚点切片内容 → 规划题型 → 分题型生成。"""
        annotation = self._session.get(VideoAnnotation, video_id)
        if annotation is None:
            logger.warning("video_annotation_missing", video_id=video_id)
            return []
        chapter = (
            self._session.get(Chapter, annotation.chapter_id)
            if annotation.chapter_id
            else None
        )
        if chapter is None or chapter.content_md is None:
            logger.warning("chapter_content_missing", video_id=video_id)
            return []
        sliced = self._slice(chapter.content_md, annotation)
        if sliced is None:
            logger.warning("anchor_slice_failed", video_id=video_id)
            return []
        text = split_long_interval(sliced)
        has_code = has_code_block(text)
        types = allocate_types(count, has_code)
        return self._generate_for_counts(video_id, types, text)

    def generate_from_document(self, course_document: str) -> list[Question]:
        """由前端传入的视频内容直读出题（不查库、不做锚点切片）。"""
        full_text = clean_markdown(course_document)
        if not full_text:
            return []
        has_code = has_code_block(full_text, min_lines=15)
        counts = plan_question_counts(len(full_text), has_code)
        text = split_long_interval(full_text)
        return self._generate_for_counts(
            "", counts, text, code_source=full_text, min_code_lines=15
        )

    def generate_chapter_exam(self, course_document: str) -> list[Question]:
        """章节考试出题：固定 20 不定项 + 5 论述 + 1 代码填空 + 1 场景。"""
        full_text = clean_markdown(course_document)
        if not full_text:
            return []
        counts = plan_chapter_exam_counts()
        text = split_long_interval(full_text)
        return self._generate_for_counts("", counts, text, code_source=full_text)

    def _generate_for_counts(
        self,
        video_id: str,
        counts: dict[str, int],
        text: str,
        *,
        code_source: str | None = None,
        min_code_lines: int = 0,
    ) -> list[Question]:
        """统一分派各题型出题（代码填空走确定性挖空，其余走 LLM）。"""
        questions: list[Question] = []
        for qtype, n in counts.items():
            if n <= 0:
                continue
            if qtype == "code_fill":
                questions.extend(
                    self._generate_code_fill(
                        video_id,
                        n,
                        code_source if code_source is not None else text,
                        min_lines=min_code_lines,
                    )
                )
            else:
                questions.extend(self._generate_type(video_id, qtype, n, text))
        return questions

    def _generate_code_fill(
        self, video_id: str, n: int, text: str, *, min_lines: int = 0
    ) -> list[Question]:
        """确定性出代码填空题：从课程文档原始代码块中挖空，答案取自原代码。"""
        questions: list[Question] = []
        for block in extract_code_blocks(text):
            if len(questions) >= n:
                break
            if min_lines > 0 and len(block.split("\n")) < min_lines:
                continue
            code, answers = blank_code(block)
            if not answers:
                continue
            questions.append(
                Question(
                    question_id="q_" + uuid.uuid4().hex[:12],
                    video_id=video_id,
                    question_type="code_fill",
                    content={"stem": _CODE_FILL_STEM, "code": code},
                    reference_answer={"answers": answers},
                    explanation="",
                )
            )
        return questions

    def _generate_type(self, video_id: str, qtype: str, n: int, text: str) -> list[Question]:
        """调用 LLM 生成 n 道 `qtype` 题（初次 + 重试一次）；失败返回空列表。"""
        prompt = self._build_prompt(qtype, n, text)
        items = call_llm_json_list(self._llm, prompt, retries=1)
        if items is not None:
            return self._build_questions(video_id, qtype, items)
        logger.warning("question_generation_failed", video_id=video_id, question_type=qtype)
        return []

    def _build_questions(self, video_id: str, qtype: str, items: list) -> list[Question]:
        """把 LLM 返回的 JSON 列表映射为领域 `Question`（跳过非字典项，字段兜底空值）。"""
        questions: list[Question] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            questions.append(
                Question(
                    question_id="q_" + uuid.uuid4().hex[:12],
                    video_id=video_id,
                    question_type=qtype,
                    content=item.get("content", {}),
                    reference_answer=item.get("reference_answer", {}),
                    explanation=item.get("explanation", ""),
                )
            )
        return questions

    def _slice(self, content_md: str, annotation: VideoAnnotation) -> str | None:
        """按视频标注切出章节正文片段：优先首/尾锚点句，失败再用标题区间兜底。"""
        sliced = slice_content_md(
            content_md,
            annotation.start_sentence or "",
            annotation.end_sentence or "",
        )
        if sliced is not None:
            return sliced
        fallback = annotation.fallback_range or ""
        if "~" not in fallback:
            return None
        start_marker, end_marker = fallback.split("~", 1)
        return self._slice_by_range(content_md, start_marker.strip(), end_marker.strip())

    def _slice_by_range(
        self, content_md: str, start_marker: str, end_marker: str
    ) -> str | None:
        """按标题区间兜底切片：在标题行中定位起止标记，返回二者之间的正文（含首尾）。"""
        if not start_marker or not end_marker:
            return None
        lines = content_md.split("\n")
        start_i: int | None = None
        end_i: int | None = None
        for i, line in enumerate(lines):
            stripped = line.strip()
            if start_i is None and stripped.startswith("#") and start_marker in stripped:
                start_i = i
            elif start_i is not None and stripped.startswith("#") and end_marker in stripped:
                end_i = i
                break
        if start_i is None or end_i is None:
            return None
        return "\n".join(lines[start_i : end_i + 1])

    def _build_prompt(self, qtype: str, n: int, text: str) -> list[dict[str, str]]:
        """构造出题提示词：系统角色 + 题型/题量/JSON 结构约束 + 课程正文。"""
        schema = _SCHEMAS.get(qtype, _SCHEMAS["short_answer"])
        instruction = (
            f"下面是课程内容，请基于它生成 {n} 道「{qtype}」题，"
            f"每道题严格按 JSON 结构输出：{schema}。"
            f"题干（stem，场景题对应 task）直接写成完整的问题，"
            f"不要出现「根据课程内容」「根据以上内容」「结合所学」这类前缀。"
            f"课程内容可能存在 OCR 或转写错别字，请按正确语义理解并纠正错字，"
            f"不要将错字照搬进题干、选项或参考答案。"
        )
        if qtype == "multi_choice":
            instruction += f"\n{_MULTI_CHOICE_INSTRUCTION}"
        elif qtype == "short_answer":
            instruction += f"\n{_SHORT_ANSWER_INSTRUCTION}"
        elif qtype == "scenario":
            instruction += f"\n{_SCENARIO_INSTRUCTION}"
        return [
            {"role": "system", "content": "你是出题 Agent，输出 JSON 数组。"},
            {
                "role": "user",
                "content": instruction + f"\n\n课程内容：\n{text}",
            },
        ]
