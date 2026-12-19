# Global prompt and identity localization

English session turns select English package-owned prompt assets; Chinese session turns retain the original assets. Unsupported explicit locales use English for backend-owned prompts while the user's requested response language remains independent. Unbound legacy prompt-builder calls retain the original Chinese behavior.

The English overlay covers core rules, safety and source honesty, Agent/Ask/Plan modes, memory and tool guides, conversation/session rules, system overview, delegation and evidence recommendations. Default compiled identity summaries, blank core memory, identity policy Markdown and eight built-in persona prompt sections are localized only when the source exactly matches its shipped template. No identity source, learned data, compiled disk artifact, policy YAML or authorization setting is rewritten by the localization layer.

Protocol tokens (including source labels, system markers and plan rejection text) and sticker catalog identifiers are intentionally preserved. User-authored content, learned memory, tool results and custom personas are not translated. Remaining runtime diagnostics, per-model prompts, compiler prompts, tool catalogs and third-party content may still contain Chinese; this increment does not guarantee a Chinese-free UI or model reasoning.

Run regression tests with:

```shell
python -m pytest tests/unit/test_prompt_global_localization.py tests/unit/test_prompt_assets.py tests/unit/test_prompt_builder_phase5.py tests/unit/test_persona.py tests/unit/test_identity.py
```
