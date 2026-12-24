"""Locale-scoped, non-destructive projection of reviewed tool documentation."""

import json
from copy import deepcopy
from functools import lru_cache
from importlib import resources

from ..localization import active_locale, normalize_locale


@lru_cache(maxsize=1)
def _english_metadata() -> dict:
    asset = resources.files("openakita").joinpath("prompts", "en", "tool_metadata.json")
    return json.loads(asset.read_text(encoding="utf-8"))


def localize_tool_metadata(tool: dict, *, locale: str | None = None) -> dict:
    """Only replace exact package-owned documentation; never change schema rules."""
    selected = normalize_locale(locale) if locale else active_locale()
    if selected != "en":
        return tool
    entries = _english_metadata().get(tool.get("name"), ())
    if not entries:
        return tool
    result = dict(tool)
    for root in {entry["path"][0] for entry in entries}:
        if root in result:
            result[root] = deepcopy(result[root])
    for entry in entries:
        parent = result
        try:
            for key in entry["path"][:-1]:
                parent = parent[key]
            key = entry["path"][-1]
            if parent[key] == entry["source"]:
                parent[key] = entry["english"]
        except (KeyError, IndexError, TypeError):
            continue
    return result
