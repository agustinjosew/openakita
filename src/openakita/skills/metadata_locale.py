"""Select published skill metadata for the current turn, preserving callable IDs."""

from ..localization import active_locale


def skill_description(skill: object) -> str:
    original = getattr(skill, "description", "") or ""
    return (getattr(skill, "description_i18n", {}) or {}).get(active_locale()) or original


def skill_display_name(skill: object) -> str:
    name = str(getattr(skill, "name", "") or getattr(skill, "skill_id", "skill"))
    official = getattr(skill, "marketplace_name", None)
    localized = (getattr(skill, "name_i18n", {}) or {}).get(active_locale())
    if isinstance(official, str) and official:
        return f"{localized or official} ({getattr(skill, 'skill_id', '') or name})"
    return f"{name} ({localized})" if localized and localized != name else name


def skill_label(english: str, chinese: str) -> str:
    return english if active_locale() == "en" else chinese
