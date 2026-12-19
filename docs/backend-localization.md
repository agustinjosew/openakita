# Backend localization

Backend-generated chat presentation text supports English and Chinese. English
is the fallback for unsupported locales; a Chinese host keeps Chinese defaults.
The desktop/web chat sends its presentation language in the standard
`Accept-Language` header when starting a turn. The streaming and synchronous
chat endpoints apply a supplied preference to the session. Omitting the header
preserves the stored session language. An explicit user language request can
still override the model's response language.

The turn locale uses a context variable with token-based restoration. Concurrent
turns can therefore use different locales without changing process-global state.
Use `localize(english, chinese)` for new backend-owned operational messages.
Do not translate user content, file contents, shell output, identifiers,
policy decisions, reason codes, or audit references.

This increment covers session metadata, tool-call narration, tool-result
summaries, selected turn status messages, and workspace path denial messages. It does not change security
profiles, path matching, approvals, or tool execution. Remaining system
prompt assets, built-in descriptions, other handler messages, IM adapters and
legacy content are not yet comprehensively localized. Model-generated reasoning
and arbitrary command output cannot be guaranteed to use one language.

Regression tests:

```sh
python -m pytest tests/unit/test_backend_localization.py tests/unit/test_filesystem_profile_path_whitelist.py
```
