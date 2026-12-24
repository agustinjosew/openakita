"""Inventory tracked localization candidates and enforce reviewed locale contracts.

No dependencies beyond Python and Git. CJK detection is a review signal,
not proof of a localization bug: source literals may be protocol tokens.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from typing import Any

CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\u3040-\u30ff\U00020000-\U000323af]")
STATIC_KEY = re.compile(r"\bt\(\s*(['\"])([A-Za-z][A-Za-z0-9_.-]+)\1")
PLACEHOLDER = re.compile(r"\{\{\s*([\w.-]+)\s*\}\}")
UI_ROOT = "apps/setup-center/src/"
CATALOG_EN = UI_ROOT + "i18n/en.json"
CATALOG_ZH = UI_ROOT + "i18n/zh.json"
REVIEWED_VIEWS = (
    UI_ROOT + "views/ChatView.tsx",
    UI_ROOT + "views/AgentManagerView.tsx",
    UI_ROOT + "views/chat/components/MessageList.tsx",
    UI_ROOT + "views/chat/components/ThinkingChain.tsx",
    UI_ROOT + "views/chat/components/MessageBubble.tsx",
)
TEXT_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".json", ".yaml", ".yml", ".md", ".txt", ".toml", ".rs", ".html", ".css", ".vue", ".svelte", ".sh", ".ps1", ".sql", ".ini", ".xml", ".cfg", ".po", ".ftl", ".properties"}


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


def tracked_paths(root: Path) -> list[str]:
    return [p.decode("utf-8") for p in git(root, "ls-files", "-z").split(b"\0") if p]


def category(path: str) -> str:
    p = PurePosixPath(path)
    parts = p.parts
    if path == CATALOG_ZH or "zh" in parts or "zh-cn" in [s.lower() for s in parts] or p.stem.lower().endswith(("_zh", "-zh", ".zh")):
        return "localized-resource"
    if path == CATALOG_EN or ("en" in parts and ("prompts" in parts or "i18n" in parts)):
        return "english-resource"
    if "tests" in parts or "__tests__" in parts or ".test." in p.name or ".spec." in p.name:
        return "test-fixture"
    if p.suffix == ".md" and ("docs" in parts or "docs-site" in parts or len(parts) == 1):
        return "documentation"
    return "source-review"


def read_text(root: Path, path: str) -> str | None:
    file = root / path
    if file.is_symlink() or not file.is_file():
        return None
    try:
        return file.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return None


def inventory(root: Path, paths: list[str]) -> dict[str, Any]:
    files = []
    counts: Counter[str] = Counter()
    scanned = 0
    skipped = []
    for path in sorted(set(paths)):
        if PurePosixPath(path).suffix.lower() not in TEXT_SUFFIXES:
            continue
        content = read_text(root, path)
        if content is None:
            skipped.append(path)
            continue
        scanned += 1
        lines = [i for i, line in enumerate(content.splitlines(), 1) if CJK.search(line)]
        if lines:
            group = category(path)
            counts[group] += len(lines)
            files.append({"path": path, "category": group, "lines": lines})
    return {"scanned_files": scanned, "unreadable_or_missing": skipped, "candidate_lines_by_category": dict(sorted(counts.items())), "files": files}


def flatten(value: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    result = {}
    for key, item in value.items():
        name = prefix + key
        if isinstance(item, dict):
            result.update(flatten(item, name + "."))
        else:
            result[name] = item
    return result


def catalog_errors(root: Path) -> list[str]:
    en = flatten(json.loads((root / CATALOG_EN).read_text(encoding="utf-8")))
    zh = flatten(json.loads((root / CATALOG_ZH).read_text(encoding="utf-8")))
    errors = [f"Missing English key: {k}" for k in sorted(zh.keys() - en.keys())]
    errors += [f"Missing Chinese key: {k}" for k in sorted(en.keys() - zh.keys())]
    for k, value in en.items():
        if CJK.search(str(value)):
            errors.append(f"CJK text in English catalog: {k}")
        if k in zh and Counter(PLACEHOLDER.findall(str(value))) != Counter(PLACEHOLDER.findall(str(zh[k]))):
            # Existing catalogs sometimes intentionally use different wording;
            # check missing variables, not the number of repetitions.
            if set(PLACEHOLDER.findall(str(value))) != set(PLACEHOLDER.findall(str(zh[k]))):
                errors.append(f"Interpolation mismatch: {k}")
    for path in REVIEWED_VIEWS:
        source = read_text(root, path)
        if source is None:
            errors.append(f"Reviewed source missing: {path}")
            continue
        for k in sorted({m.group(2) for m in STATIC_KEY.finditer(source)} - en.keys()):
            errors.append(f"Missing reviewed UI key: {path}: {k}")
    return errors


def new_candidates(root: Path, base_ref: str) -> list[dict[str, Any]]:
    # Verify the reference; do not silently treat an unavailable baseline as empty.
    base = git(root, "rev-parse", "--verify", base_ref + "^{commit}").decode().strip()
    changed = git(root, "diff", "--name-only", "--no-renames", "-z", base, "--").split(b"\0")
    existing = set(tracked_paths(root))
    result = []
    for raw in changed:
        if not raw:
            continue
        path = raw.decode("utf-8")
        if path not in existing or PurePosixPath(path).suffix.lower() not in TEXT_SUFFIXES:
            continue
        if category(path) not in {"source-review", "english-resource"}:
            continue
        current = read_text(root, path)
        if current is None:
            continue
        try:
            old = git(root, "show", f"{base}:{path}").decode("utf-8-sig")
        except subprocess.CalledProcessError:
            old = ""
        remaining = Counter(line.strip() for line in old.splitlines() if CJK.search(line))
        lines = []
        for i, line in enumerate(current.splitlines(), 1):
            if not CJK.search(line):
                continue
            normalized = line.strip()
            if remaining[normalized]:
                remaining[normalized] -= 1
            else:
                lines.append(i)
        if lines:
            result.append({"path": path, "lines": lines})
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--report", type=Path, help="Write complete JSON inventory (paths and line numbers, no source text)")
    parser.add_argument("--base-ref", help="Optional Git baseline for new candidate detection")
    parser.add_argument("--strict-new", action="store_true", help="Fail on new source/English CJK candidate lines; requires --base-ref")
    args = parser.parse_args(argv)
    if args.strict_new and not args.base_ref:
        parser.error("--strict-new requires --base-ref")
    try:
        root = args.root.resolve()
        report = inventory(root, tracked_paths(root))
        errors = catalog_errors(root)
        report["catalog_errors"] = errors
        report["new_candidates"] = new_candidates(root, args.base_ref) if args.base_ref else []
        if args.report:
            args.report.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
        print(f"Tracked text files scanned: {report['scanned_files']}")
        print("CJK candidate lines (not confirmed bugs):", report["candidate_lines_by_category"])
        print(f"Unreadable or missing tracked text files: {len(report['unreadable_or_missing'])}")
        print(f"Files with new candidates: {len(report['new_candidates'])}")
        for error in errors:
            print("ERROR:", error)
        for item in report["new_candidates"]:
            print(f"REVIEW: {item['path']}: {item['lines']}")
        return int(bool(errors or (args.strict_new and report["new_candidates"])))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Localization audit failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
