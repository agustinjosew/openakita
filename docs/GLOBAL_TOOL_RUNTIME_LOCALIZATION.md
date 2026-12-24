# Global tool, skill and runtime localization

The existing turn locale selects English documentation for non-Chinese locales
and retains the original Chinese documentation for Chinese turns. Unbound
legacy callers retain their existing behavior.

## Scope

- Reviewed metadata overlay for 28 frequently used built-in tools (127 text
  fields). Exact source/path matching prevents application to changed or custom
  documentation. No tool identifiers, parameters, required fields, defaults,
  enums, approval classes or executable payloads are changed.
- Provider schemas, progressive tool catalogs, tool discovery, and detailed tool
  information use the same metadata projection.
- Skill catalogs and tool schemas select published localized skill names and
  descriptions without rewriting skill bodies, scripts, arguments, IDs or
  permissions. Catalog caches distinguish locales; the disk snapshot retains
  only legacy unbound entries.
- English model-family and runtime environment prompts preserve the execution
  boundary, Python environment uses and agent identity placeholder.

This is a bounded increment, not a full translation of the project. Other
tool metadata (including example payloads, triggers and warnings), third-party
skill instructions, untranslated usage hints, IM/runtime diagnostics and
protocol markers remain unchanged. English and Chinese remain supported.

## Validation

Run from a development installation:

```powershell
python -m pytest tests/unit/test_tool_skill_runtime_localization.py tests/unit/test_backend_localization.py tests/unit/test_prompt_global_localization.py tests/unit/test_external_skill_catalog.py -q
```

Validate with the same language and model on the desktop: inspect a tool
description, enumerate skills, use a harmless tool inside an approved
workspace, switch to Chinese and repeat. Do not change policy settings,
permissions, or existing user identity files for localization.
