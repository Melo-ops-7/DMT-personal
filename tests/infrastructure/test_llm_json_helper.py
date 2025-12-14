from shared.infrastructure.config import Settings
from shared.infrastructure.llm.deepseek import DeepSeekAdapter
from shared.infrastructure.llm.fake import FakeLLMAdapter
from shared.infrastructure.llm.factory import get_llm
from shared.infrastructure.llm.json_helper import (
    call_llm_json_dict,
    call_llm_json_list,
    parse_llm_json_dict,
    parse_llm_json_list,
    strip_code_fence,
)


def test_strip_code_fence_removes_json_fence():
    assert strip_code_fence('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert strip_code_fence('```\n[1, 2]\n```') == "[1, 2]"
    assert strip_code_fence('  {"x": 2}  ') == '{"x": 2}'


def test_parse_llm_json_dict_and_list():
    assert parse_llm_json_dict('```json\n{"k": "v"}\n```') == {"k": "v"}
    assert parse_llm_json_dict("[1, 2]") is None
    assert parse_llm_json_list('{"k": 1}') == [{"k": 1}]
    assert parse_llm_json_list("garbage") is None


def test_call_llm_json_dict_retries_and_falls_back():
    llm = FakeLLMAdapter(responses=["bad json", '```json\n{"ok": true}\n```'])
    assert call_llm_json_dict(llm, [{"role": "user", "content": "hi"}], default={"ok": False}) == {
        "ok": True
    }

    bad_llm = FakeLLMAdapter(responses=["bad1", "bad2"])
    assert call_llm_json_dict(bad_llm, [{"role": "user", "content": "hi"}], default={"ok": False}) == {
        "ok": False
    }


def test_call_llm_json_list_retries():
    llm = FakeLLMAdapter(responses=["not json", '[{"q": 1}]'])
    assert call_llm_json_list(llm, [{"role": "user", "content": "hi"}]) == [{"q": 1}]


def test_factory_qwen_and_openai_compatible():
    qwen_llm = get_llm(
        Settings(
            _env_file=None,
            llm_provider="qwen",
            dashscope_api_key="sk-qwen",
            dashscope_chat_model="qwen-plus",
        )
    )
    assert isinstance(qwen_llm, DeepSeekAdapter)
    assert qwen_llm._model == "qwen-plus"

    compat_llm = get_llm(
        Settings(
            _env_file=None,
            llm_provider="openai_compatible",
            llm_api_key="sk-custom",
            llm_base_url="https://example.com/v1",
            llm_model="custom-model",
        )
    )
    assert isinstance(compat_llm, DeepSeekAdapter)
    assert compat_llm._model == "custom-model"
