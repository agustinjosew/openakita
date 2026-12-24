"""Runtime presentation must not alter tool data or language isolation."""

from concurrent.futures import ThreadPoolExecutor

from openakita.localization import runtime_english, use_locale
from openakita.tools.handlers.config import ConfigHandler
from openakita.tools.handlers.desktop import DesktopHandler
from openakita.tools.handlers.filesystem import FilesystemHandler
from openakita.tools.handlers.web_search import _format_search_timeout


def test_runtime_language_selection_is_scoped():
    assert not runtime_english()
    with use_locale("es-AR"):
        assert runtime_english()
        with use_locale("zh-CN"):
            assert not runtime_english()
        assert runtime_english()
    assert not runtime_english()


def test_shell_diagnostic_and_exit_meaning_switch_per_turn():
    for locale, missing, meaning in [
        ("en", "requires 'command'", "No matches"),
        ("zh", "缺少必要参数", "无匹配结果"),
        ("en", "requires 'command'", "No matches"),
    ]:
        with use_locale(locale):
            result = FilesystemHandler._format_run_shell_missing_command({"script": "echo 原文"})
            assert missing in result
            assert "script" in result and "command" in result
            assert FilesystemHandler._interpret_exit_code("grep needle", 1).startswith(meaning)
            assert FilesystemHandler._interpret_exit_code("grep needle", 17) is None


def test_desktop_result_preserves_external_payload():
    handler = DesktopHandler(None)
    payload = {"success": False, "error": "原始错误"}
    with use_locale("en"):
        assert handler._format_result("desktop_click", payload) == "Error: 原始错误"
    with use_locale("zh"):
        assert handler._format_result("desktop_click", payload) == "错误: 原始错误"
    assert payload == {"success": False, "error": "原始错误"}


def test_concurrent_locales_are_isolated():
    def render(locale):
        with use_locale(locale):
            return _format_search_timeout("news", 3)

    with ThreadPoolExecutor(max_workers=2) as pool:
        english, chinese = pool.map(render, ["en", "zh"])
    assert "News search" in english and "3" in english
    assert "新闻搜索" in chinese and "3" in chinese

def test_configuration_constraint_message_does_not_change_validation():
    handler = object.__new__(ConfigHandler)
    for locale, expected in [("en", "recommended"), ("zh", "推荐"), ("en", "recommended")]:
        with use_locale(locale):
            assert expected in handler._check_int_constraints("max_iterations", 14)
            assert handler._check_int_constraints("max_iterations", 300) is None
