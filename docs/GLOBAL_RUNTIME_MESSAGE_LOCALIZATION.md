# Global runtime message localization

This increment localizes backend-owned runtime messages for explicitly bound
English sessions (including unsupported client languages routed to English).
Chinese sessions and unbound legacy runtime calls retain their previous text.

## Scope

- Filesystem and shell success, errors, pagination and repair guard messages.
- Tool executor interruption, permission, RiskGate and approval messages.
- System diagnostics, workspace map, desktop automation, MCP, web fetch and
  web search presentation.
- Browser, knowledge, scheduling, memory and configuration diagnostics.
- Per-language read-file and memory-search cache keys and runtime selection of shell exit labels.

Tool IDs, arguments, return metadata, permission decisions, command execution,
and raw file/command/provider content are not translated. Pagination markers
remain unchanged; interruption recognition accepts both language variants.
Neither locale changes authorization requirements.

## Verification

Run `python -m compileall -q src/openakita` and
`python -m pytest tests/unit/test_runtime_message_localization.py -q` alongside
the backend localization, prompt, metadata, external catalog, and classifier
regressions. Test English and Chinese sessions with identical commands and
compare raw output, approval decisions, and file hashes.

This is not a complete audit of every runtime string. Other handlers, policy
reason producers, background/unbound diagnostics, frontend hardcoded strings,
third-party data and model-generated reasoning are outside this change.
