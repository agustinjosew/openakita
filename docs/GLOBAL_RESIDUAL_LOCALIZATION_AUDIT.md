# Residual localization audit and quality gate

Baseline: `8d2f1f93a451de835a874506cdbffb294439c2c6`.

## Resolved findings

- English catalog lacked 15 organization keys present in Chinese.
- Reviewed chat and agent-management components referenced keys absent in
  both catalogs. Add both translations, including security confirmation,
  tool details, history navigation, model selection and keyboard shortcuts.
- Move selected hardcoded chat process, task checkpoint, budget, slash
  command and message paging labels into the bilingual catalog.
- Localize the tool-result truncation notice without changing raw content.

Do not translate identifiers, event codes, accepted command aliases, content
submitted by users, or returned values from tools. Catalog coverage does not
assert that model-generated text or backend messages are English.

## Quality gate

The CI localization job uses Python's standard library and Git only.
It enforces catalog key parity, English catalog CJK checks, interpolation
variable parity and static key coverage of the five reviewed views. It also
inventories CJK candidate lines throughout Git-tracked text files. The
inventory categorizes files by purpose, not by proven defects; comments,
protocol literals and fixtures may legitimately contain CJK characters.

Run from a complete checkout:

```powershell
python scripts/check_localization.py --report "$env:TEMP\openakita-localization-audit.json"
python -m unittest discover -s tests/unit -p test_localization_audit.py
```

To inspect subsequent additions against a verified Git reference, pass
`--base-ref <commit>`. Add `--strict-new` to reject new CJK candidate lines
in source or English resources. This optional strict check conservatively
flags comments and legitimate localized literals for review, too; it is not
enabled in CI by default. It compares tracked files, not ignored/untracked
files, and does not translate or modify files.

The full-checkout inventory and frontend build must be run in CI or locally:
the development environment only had connector access to selected remote
files, not a complete checkout. Other hardcoded UI and backend strings,
dynamic translation keys, third-party data, non-UTF-8 files and LLM reasoning
remain subject to review. No upstream PR or packaging is required for this
increment.
