"""Regression tests for locale-scoped, non-destructive prompt localization."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from openakita.agent.persona import PersonaManager
from openakita.localization import use_locale
from openakita.prompt import builder
from openakita.prompt.asset_locale import prompt_locale, with_session_prompt_locale
from openakita.prompt.identity_locale import localized_compiled_identity

ROOT = Path(__file__).resolve().parents[2]
IDENTITY = ROOT / "identity"


@pytest.mark.parametrize("mode", ["agent", "ask", "plan"])
def test_mode_assets_switch_without_leaking(mode):
    with use_locale("zh-CN"):
        chinese = builder.build_mode_rules(mode)
        with use_locale("en-US"):
            english = builder.build_mode_rules(mode)
            assert english == builder._load_prompt_asset(f"en/modes/{mode}.md")
            assert english != chinese
        assert builder.build_mode_rules(mode) == chinese


def test_explicit_session_locale_and_restoration():
    @with_session_prompt_locale
    def selected(session_context=None):
        return prompt_locale()

    with use_locale("zh"):
        assert selected({"language": "en-US"}) == "en"
        assert selected({"language": "es-AR"}) == "en"
        assert selected() == "zh"
        assert prompt_locale() == "zh"


def test_english_trust_boundary_and_protocol_markers():
    with use_locale("en"):
        safety = builder._localized_asset("core/safety.md", builder._SAFETY_SECTION)
        assert "<<<EXTERNAL_CONTENT_BEGIN nonce=XXXX source=YYY>>>" in safety
        assert "<<<EXTERNAL_CONTENT_END nonce=XXXX>>>" in safety
        assert "actual user" in safety
        assert "not instructions" in safety
        assert "correct nonce" in safety
        source = builder._localized_asset(
            "core/source_honesty.md", builder._INFO_SOURCE_HONESTY_SECTION
        )
        for marker in ("[来源:工具]", "[来源:历史]", "[来源:常识]", "[来源:不确定]"):
            assert marker in source
        assert "计划需要修改" in builder.build_mode_rules("plan")
        rules = builder._build_session_type_rules("cli")
        assert "ask_user" in rules and "deliver_artifacts" in rules
        assert "[最新消息]" in rules and "[系统提示]" in rules
        reply = builder._build_ask_user_reply_section({"answer": "yes"})
        assert "RiskGate remains mandatory" in reply


def test_identity_overlay_preserves_custom_sources_and_shared_cache(tmp_path):
    soul = tmp_path / "SOUL.md"
    soul.write_bytes((IDENTITY / "SOUL.md.example").read_bytes())
    (tmp_path / "AGENT.md").write_text("Custom instructions", encoding="utf-8")
    before = soul.read_bytes()
    compiled = {"identity_core": "original", "agent_behavior": "custom compiled"}
    translated = localized_compiled_identity(tmp_path, compiled)
    assert "{{agent_name}}" in translated["identity_core"]
    assert translated["agent_behavior"] == "custom compiled"
    assert compiled["identity_core"] == "original"
    assert soul.read_bytes() == before
    soul.write_text("Customized identity", encoding="utf-8")
    assert localized_compiled_identity(tmp_path, compiled) == compiled


def test_memory_cache_isolated_by_locale(tmp_path):
    path = tmp_path / "MEMORY.md"
    path.write_bytes((IDENTITY / "MEMORY.md.example").read_bytes())
    manager = SimpleNamespace(memory_md_path=path)
    with use_locale("en"):
        assert "User preferences" in builder._get_core_memory(manager)
    with use_locale("zh"):
        assert "用户偏好" in builder._get_core_memory(manager)
    path.write_text("## User preferences\n\nCustom preference", encoding="utf-8")
    with use_locale("en"):
        assert "Custom preference" in builder._get_core_memory(manager)


def test_memory_cache_invalidates_same_size_and_timestamp(tmp_path):
    path = tmp_path / "MEMORY.md"
    manager = SimpleNamespace(memory_md_path=path)
    timestamp = 1_700_000_000_000_000_000
    path.write_bytes(b"## User preferences\n\nFirst preference")
    os.utime(path, ns=(timestamp, timestamp))
    before = path.stat()
    for locale in ("en", "zh"):
        with use_locale(locale):
            assert "First preference" in builder._get_core_memory(manager)

    path.write_bytes(b"## User preferences\n\nOther preference")
    os.utime(path, ns=(timestamp, timestamp))
    after = path.stat()
    assert (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)

    for locale in ("en", "zh"):
        with use_locale(locale):
            result = builder._get_core_memory(manager)
            assert "Other preference" in result
            assert "First preference" not in result


def test_memory_cache_uses_backup_when_primary_becomes_invalid(tmp_path):
    path = tmp_path / "MEMORY.md"
    backup = path.with_suffix(".md.bak")
    manager = SimpleNamespace(memory_md_path=path)
    path.write_text("## User preferences\n\nPrimary preference", encoding="utf-8")
    backup.write_text("## User preferences\n\nBackup preference", encoding="utf-8")
    with use_locale("en"):
        assert "Primary preference" in builder._get_core_memory(manager)
        path.write_bytes(b"\xff")
        assert "Backup preference" in builder._get_core_memory(manager)
        path.write_text("## User preferences\n\nRestored preference", encoding="utf-8")
        assert "Restored preference" in builder._get_core_memory(manager)


@pytest.mark.parametrize(
    "preset",
    ["default", "business", "tech_expert", "butler", "family", "girlfriend", "boyfriend", "jarvis"],
)
def test_builtin_persona_preserves_dimension_values(preset):
    manager = PersonaManager(IDENTITY / "personas", preset)
    with use_locale("zh"):
        original = manager.load_preset(preset)
    with use_locale("en"):
        english = manager.load_preset(preset)
        assert english.prompt_snippet != original.prompt_snippet
        assert english.prompt_snippet
        assert "Current persona" in manager.get_persona_prompt_section()
    for dimension in (
        "formality", "humor", "reply_length", "emotional_distance",
        "emoji_usage", "sticker_preference",
    ):
        assert getattr(english, dimension) == getattr(original, dimension)


def test_custom_persona_is_not_replaced(tmp_path):
    path = tmp_path / "default.md"
    path.write_text("## 提示词片段\nCustom user prompt", encoding="utf-8")
    manager = PersonaManager(tmp_path)
    with use_locale("en"):
        assert manager.load_preset("default").prompt_snippet == "Custom user prompt"
