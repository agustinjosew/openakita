"""Regression coverage for the backend presentation locale."""

import asyncio
from types import SimpleNamespace

import pytest

from openakita import localization
from openakita.core._reasoning_runtime import ReasoningEngine
from openakita.prompt.builder import _build_session_metadata_section
from openakita.sessions.session import SessionConfig


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("en-US,en;q=0.8", "en"),
        ("zh-CN,en;q=0.5", "zh"),
        ("en;q=0.5,zh;q=0.9", "zh"),
        ("es-AR,fr;q=0.5", "en"),
        ("zh;q=0,en;q=1", "en"),
        ("zh;q=invalid", "en"),
    ],
)
def test_preferred_locale(header, expected):
    assert localization.preferred_locale(header) == expected


@pytest.mark.parametrize(("host", "expected"), [("zh_CN", "zh"), ("es_AR", "en"), (None, "en")])
def test_session_default(monkeypatch, host, expected):
    monkeypatch.setattr(localization, "getlocale", lambda: (host, "UTF-8"))
    assert SessionConfig().language == expected


def test_request_preference_and_omission():
    session = SimpleNamespace(config=SessionConfig(language="zh"))
    localization.apply_request_locale(session, None)
    assert session.config.language == "zh"
    localization.apply_request_locale(session, "en-US")
    assert session.config.language == "en"
    localization.apply_request_locale(session, "zh-TW")
    assert session.config.language == "zh"


def test_concurrent_turns_do_not_share_locale():
    async def run():
        async def turn(language):
            session = SimpleNamespace(config=SessionConfig(language=language))
            token = localization.bind_session_locale(session)
            try:
                await asyncio.sleep(0)
                return localization.localize("Reading", "正在读取")
            finally:
                localization.reset_session_locale(token)

        with localization.use_locale("en"):
            assert await asyncio.gather(turn("zh"), turn("en")) == ["正在读取", "Reading"]
            assert localization.current_locale() == "en"

    asyncio.run(run())


def test_locale_restored_after_error():
    with localization.use_locale("zh"):
        with pytest.raises(RuntimeError), localization.use_locale("en"):
            raise RuntimeError("test")
        assert localization.current_locale() == "zh"


@pytest.mark.parametrize(
    ("language", "heading", "instruction"),
    [
        ("en", "## Current session", "unless the user explicitly requests a different language"),
        ("zh", "## 当前会话", "除非用户在消息中明确切换了语言"),
    ],
)
def test_session_metadata(language, heading, instruction):
    metadata = _build_session_metadata_section(
        {"language": language, "channel": "desktop", "session_id": "test-id"}
    )
    assert heading in metadata
    assert instruction in metadata
    assert "test-id" in metadata
    if language == "en":
        assert "会话语言" not in metadata


@pytest.mark.parametrize(
    ("locale", "description", "summary", "error_prefix"),
    [
        ("en", "Reading canary.txt...", "Read (1 lines, 3 characters)", "Error:"),
        ("zh", "正在读取 canary.txt...", "已读取 (1 行, 3 字符)", "出错:"),
    ],
)
def test_tool_narration(locale, description, summary, error_prefix):
    with localization.use_locale(locale):
        assert ReasoningEngine._describe_tool_call(
            "read_file", {"path": "C:/test/canary.txt"}
        ) == description
        assert ReasoningEngine._summarize_tool_result("read_file", "abc") == summary
        error = ReasoningEngine._summarize_tool_result(
            "read_file", "❌ outside_allowed_roots (sha256:abc)"
        )
        assert error.startswith(error_prefix)
        assert "outside_allowed_roots" in error
        assert "sha256:abc" in error
