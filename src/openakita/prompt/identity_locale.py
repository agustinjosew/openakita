"""Read-only localization of untouched, shipped identity templates."""

from importlib import resources
from pathlib import Path


def localized_default_text(content: str, template: str, asset: str) -> str:
    """Never translate learned, custom, or otherwise modified identity content."""
    from ..agent.identity import _resolve_bundled_identity_template

    try:
        original = _resolve_bundled_identity_template(template)
        if original is not None and content == original.read_text(encoding="utf-8"):
            return resources.files("openakita").joinpath(
                "prompts", "en", *asset.split("/")
            ).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        pass
    return content


def localized_compiled_identity(
    identity_dir: Path, compiled: dict[str, str]
) -> dict[str, str]:
    """Overlay immutable translations without changing the compiler cache or disk."""
    from .compiler import _enforce_token_limit

    result = dict(compiled)
    for name, key, limit in (
        ("SOUL", "identity_core", 600),
        ("AGENT", "agent_behavior", 450),
        ("USER", "user_profile_core", 300),
    ):
        try:
            original = (identity_dir / f"{name}.md").read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        translated = localized_default_text(
            original, f"{name}.md.example", f"identity/{key}.md"
        )
        if translated != original:
            result[key] = _enforce_token_limit(translated.strip(), limit)
    return result
