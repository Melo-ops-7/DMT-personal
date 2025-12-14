from contexts.sales_assistant.domain.faq import FAQ_MIN_SCORE
from contexts.sales_assistant.infrastructure.local_faq_kb import LocalMarkdownFaqKB


def test_local_faq_kb_hits_enrollment_and_employment_questions():
    kb = LocalMarkdownFaqKB()
    hits_enroll = kb.search("请问报名流程和开通权限是怎么样的？")
    assert hits_enroll and hits_enroll[0].score >= FAQ_MIN_SCORE
    assert "报名" in hits_enroll[0].question

    hits_job = kb.search("学完包就业吗？有没有就业辅导？")
    assert hits_job and hits_job[0].score >= FAQ_MIN_SCORE
    assert "就业" in hits_job[0].question


def test_local_faq_kb_hits_study_questions():
    kb = LocalMarkdownFaqKB()
    hits_self = kb.search("零基础可以自学吗？")
    assert hits_self and hits_self[0].score >= FAQ_MIN_SCORE
    assert "零基础" in hits_self[0].question or "自学" in hits_self[0].question

    hits_period = kb.search("一般学习周期要多久？")
    assert hits_period and hits_period[0].score >= FAQ_MIN_SCORE
    assert "周期" in hits_period[0].question


def test_local_faq_kb_unrelated_question_below_threshold():
    kb = LocalMarkdownFaqKB()
    hits = kb.search("火星表面平均气温是多少度")
    assert not [h for h in hits if h.score >= FAQ_MIN_SCORE]
