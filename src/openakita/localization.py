"""Backend-owned presentation language, isolated to the current agent turn."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from locale import getlocale
from typing import Literal

Locale = Literal["en", "zh"]
_active_locale: ContextVar[Locale | None] = ContextVar("backend_locale", default=None)


def normalize_locale(value: object) -> Locale:
    """Use English for unsupported locales; preserve Chinese variants."""
    if (
        isinstance(value, str)
        and value.strip().replace("_", "-").lower().split("-")[0] == "zh"
    ):
        return "zh"
    return "en"


def default_locale() -> Locale:
    """Preserve Chinese installations; otherwise default to English."""
    try:
        return normalize_locale(getlocale()[0])
    except (ValueError, OSError):
        return "en"


def active_locale() -> Locale | None:
    """Return the explicitly bound turn locale, if any."""
    return _active_locale.get()


def current_locale() -> Locale:
    return _active_locale.get() or default_locale()


def session_language(session: object) -> str:
    value = getattr(getattr(session, "config", None), "language", None)
    return value if isinstance(value, str) and value.strip() else current_locale()


def bind_session_locale(session: object) -> Token:
    return _active_locale.set(normalize_locale(session_language(session)))


def reset_session_locale(token: Token) -> None:
    _active_locale.reset(token)


@contextmanager
def use_locale(locale: str) -> Iterator[None]:
    token = _active_locale.set(normalize_locale(locale))
    try:
        yield
    finally:
        _active_locale.reset(token)


def localize(english: str, chinese: str, *, locale: str | None = None) -> str:
    """Select only backend-owned text, never translate user or tool data."""
    selected = normalize_locale(locale) if locale else current_locale()
    return chinese if selected == "zh" else english


def preferred_locale(header: str) -> Locale:
    """Resolve supported Accept-Language ranges by quality, then wire order."""
    candidates: list[tuple[float, Locale]] = []
    for item in header.split(","):
        language, *parameters = item.strip().split(";")
        primary = language.strip().lower().replace("_", "-").split("-")[0]
        if primary not in {"en", "zh", "*"}:
            continue
        quality = 1.0
        for parameter in parameters:
            key, _, value = parameter.strip().partition("=")
            if key.lower() == "q":
                try:
                    quality = float(value)
                except ValueError:
                    quality = 0.0
        if 0 < quality <= 1:
            candidates.append((quality, normalize_locale(primary)))
    return max(candidates, key=lambda candidate: candidate[0])[1] if candidates else "en"


def apply_request_locale(session: object, header: str | None) -> None:
    """A supplied client language updates the session; omission preserves it."""
    config = getattr(session, "config", None)
    if config is not None and isinstance(header, str) and header.strip():
        config.language = preferred_locale(header)


def runtime_english() -> bool:
    """Select English for an explicitly bound non-Chinese runtime turn."""
    return active_locale() == "en"
