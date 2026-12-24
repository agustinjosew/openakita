"""Regression coverage for localized metadata and preserved tool contracts."""

import ast
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from openakita.localization import use_locale
from openakita.skills.metadata_locale import skill_description, skill_display_name
from openakita.tools.metadata_locale import _english_metadata, localize_tool_metadata

ROOT = Path(__file__).resolve().parents[2]


def _source_definitions():
    tools = {}
    for path in (ROOT / "src/openakita/tools/definitions").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Dict):
                continue
            try:
                definition = ast.literal_eval(node)
            except (ValueError, TypeError):
                continue
            if "name" in definition and "input_schema" in definition:
                tools[definition["name"]] = definition
    return tools


@pytest.mark.parametrize("tool_name", sorted(_english_metadata()))
def test_reviewed_metadata_matches_source_and_preserves_contract(tool_name):
    original = _source_definitions()[tool_name]
    before = deepcopy(original)
    expected = deepcopy(original)
    for entry in _english_metadata()[tool_name]:
        parent = expected
        for segment in entry["path"][:-1]:
            parent = parent[segment]
        key = entry["path"][-1]
        assert parent[key] == entry["source"]
        assert key in {"description", "detail", "short_description"}
        parent[key] = entry["english"]
    with use_locale("en"):
        assert localize_tool_metadata(original) == expected
    with use_locale("zh"):
        assert localize_tool_metadata(original) is original
    assert original == before


def test_unknown_and_custom_tool_descriptions_are_preserved():
    custom = {"name": "custom_tool", "description": "自定义"}
    changed = {"name": "read_file", "detail": "自定义详细信息"}
    with use_locale("es-AR"):
        assert localize_tool_metadata(custom) is custom
        assert localize_tool_metadata(changed)["detail"] == changed["detail"]


def test_skill_translation_keeps_callable_identity_and_fallback():
    skill = SimpleNamespace(
        name="test-skill", skill_id="external/test-skill", marketplace_name="原始名称",
        name_i18n={"en": "Test skill"}, description="说明",
        description_i18n={"en": "Description"},
    )
    with use_locale("en"):
        assert skill_description(skill) == "Description"
        assert skill_display_name(skill) == "Test skill (external/test-skill)"
    with use_locale("zh"):
        assert skill_description(skill) == "说明"
        assert skill_display_name(skill) == "原始名称 (external/test-skill)"
    assert skill.description == "说明"


def test_catalog_locale_restored_and_schema_localized():
    from openakita.tools.catalog import ToolCatalog

    original = _source_definitions()["read_file"]
    catalog = ToolCatalog([original])
    with use_locale("zh"):
        chinese = catalog.get_tool_info_formatted("read_file")
        with use_locale("en"):
            assert "Read file contents with pagination" in catalog.get_tool_info_formatted("read_file")
            assert catalog.get_tool_info("read_file")["input_schema"]["properties"]["path"]["description"] == "File path"
        assert catalog.get_tool_info_formatted("read_file") == chinese


@pytest.mark.parametrize("model", ["qwen", "gpt", "claude", "gemini"])
def test_model_prompts_localized(model):
    from openakita.prompt import builder

    with use_locale("en"):
        assert "You are OpenAkita" in builder._select_base_prompt(model)
        assert "You are Custom Agent" in builder._select_base_prompt(model, "Custom Agent")
    with use_locale("zh"):
        assert "你是 OpenAkita" in builder._select_base_prompt(model)


def test_runtime_cache_isolated_by_locale(tmp_path, monkeypatch):
    from openakita.prompt import builder
    from openakita.prompt.asset_locale import prompt_locale

    monkeypatch.setattr(builder, "_runtime_section_cache", None)
    monkeypatch.setattr(builder, "_build_runtime_section_uncached", lambda cwd: prompt_locale())
    with use_locale("zh"):
        assert builder._build_runtime_section(str(tmp_path)) == "zh"
        with use_locale("en"):
            assert builder._build_runtime_section(str(tmp_path)) == "en"
            assert "Runtime environment" in builder._build_runtime_section_compact(str(tmp_path))
        assert builder._build_runtime_section(str(tmp_path)) == "zh"
