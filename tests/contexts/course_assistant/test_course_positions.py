from contexts.course_assistant.domain.positions import POSITIONS, normalize_position_name


def test_positions_contain_three_job_roles():
    assert POSITIONS == ("Java 开发岗", "大模型算法岗", "大模型应用开发岗")


def test_normalize_position_name():
    assert normalize_position_name("Java 开发岗") == "Java 开发岗"
    assert normalize_position_name("我想学大模型应用") == "大模型应用开发岗"
    assert normalize_position_name("算法") == "大模型算法岗"
    assert normalize_position_name("不知道") is None
