"""Select translated package-owned prompts without changing conversation data."""

from functools import wraps
from inspect import signature

from ..localization import active_locale, use_locale


def prompt_locale() -> str:
    """Retain the legacy language for callers without any session context."""
    return active_locale() or "zh"


def with_session_prompt_locale(function):
    """Honor explicit session metadata for direct and streaming builder calls."""
    params = signature(function)

    @wraps(function)
    def wrapped(*args, **kwargs):
        context = params.bind_partial(*args, **kwargs).arguments.get("session_context")
        language = context.get("language") if isinstance(context, dict) else None
        if language:
            with use_locale(language):
                return function(*args, **kwargs)
        return function(*args, **kwargs)

    return wrapped
