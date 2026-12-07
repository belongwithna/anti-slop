#!/usr/bin/env python3
"""Structural validator for the ASDI skill package.

Checks required files, YAML frontmatter, internal links, JSON/YAML syntax,
knowledge entries, schemas, benchmark scenarios, agent adapters, and embedded
secrets. Uses only the Python standard library.

Usage:
    python scripts/validate_skill.py [package-root]
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REQUIRED_FILES = [
    "SKILL.md",
    "README.md",
    "LICENSE",
    "PROGRESS.md",
    "agents/openai.yaml",
    "agents/claude-code.md",
    "agents/gemini-cli.md",
    "agents/opencode.md",
    "agents/generic.md",
    "references/design-principles.md",
    "references/reference-analysis.md",
    "references/design-dna-schema.md",
    "references/research-protocol.md",
    "references/validation-rubric.md",
    "references/platform-adaptation.md",
    "references/reference-library.md",
    "references/workflows.md",
    "references/anti-slop-engine.md",
    "references/creative-direction.md",
    "references/design-system-generation.md",
    "references/security-model.md",
    "references/capability-matrix.md",
    "docs/ARCHITECTURE.md",
    "docs/INSTALLATION.md",
    "docs/USAGE.md",
    "docs/WORKFLOWS.md",
    "docs/KNOWLEDGE-BASE.md",
    "docs/REFERENCE-MANAGEMENT.md",
    "docs/COMPATIBILITY.md",
    "docs/TESTING.md",
    "docs/SECURITY.md",
    "docs/CHANGELOG.md",
    "knowledge/schema/knowledge-entry.schema.json",
    "knowledge/schema/design-dna.schema.json",
    "knowledge/schema/project-profile.schema.json",
    "knowledge/schema/reference-manifest.schema.json",
    "knowledge/index/index.json",
    "benchmarks/scenarios.json",
    "scripts/asdi.py",
]

REQUIRED_DIRS = [
    "knowledge/principles",
    "knowledge/typography",
    "knowledge/layout",
    "knowledge/color",
    "knowledge/interaction",
    "knowledge/accessibility",
    "knowledge/components",
    "knowledge/industries",
    "knowledge/platforms",
    "knowledge/patterns",
    "tests",
]

SECRET_SCAN_DIRS = ["references", "docs", "knowledge", "agents"]
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
]


def _check(failures: list[str], warnings: list[str], name: str, ok: bool, detail: str = "") -> None:
    if not ok:
        failures.append(f"{name}: {detail}" if detail else name)
    elif detail:
        warnings.append(f"{name}: {detail}")


def _read_frontmatter(text: str) -> tuple[dict[str, str] | None, str | None]:
    if not text.startswith("---\n"):
        return None, "SKILL.md must start with '---' on its own line"
    end = text.find("\n---\n", 4)
    if end < 0:
        return None, "missing closing frontmatter delimiter"
    block = text[4:end]
    data: dict[str, str] = {}
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            return None, f"invalid frontmatter line: {line!r}"
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data, None


def _extract_links(text: str) -> list[str]:
    links = []
    links.extend(re.findall(r"\[[^\]]*\]\(([^)]+)\)", text))
    links.extend(re.findall(r"`((?:references|docs|scripts|knowledge|benchmarks|agents)/[^`\s]+)`", text))
    return links


def validate_package(root: Path | str | None = None) -> dict:
    root = Path(root) if root else Path(__file__).resolve().parents[1]
    failures: list[str] = []
    warnings: list[str] = []
    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})
        _check(failures, warnings, name, ok, detail)

    # Required files and directories
    missing = [name for name in REQUIRED_FILES if not (root / name).is_file()]
    record("required files", not missing, f"missing: {', '.join(missing)}" if missing else "")
    missing_dirs = [name for name in REQUIRED_DIRS if not (root / name).is_dir()]
    record("required directories", not missing_dirs, f"missing: {', '.join(missing_dirs)}" if missing_dirs else "")

    # Frontmatter
    skill_text = (root / "SKILL.md").read_text(encoding="utf-8") if (root / "SKILL.md").is_file() else ""
    frontmatter, error = _read_frontmatter(skill_text)
    record("frontmatter delimiters", error is None, error or "")
    if frontmatter:
        name = frontmatter.get("name", "")
        description = frontmatter.get("description", "")
        record("frontmatter name", bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)), name)
        record("frontmatter name length", 0 < len(name) <= 64, f"{len(name)} characters")
        record("frontmatter description", len(description) >= 40, f"{len(description)} characters")
        record(
            "frontmatter keys",
            set(frontmatter) <= {"name", "description", "license", "allowed-tools", "metadata"},
            f"keys: {sorted(frontmatter)}",
        )

    # Internal links
    broken: list[str] = []
    for markdown in list(root.glob("*.md")) + list((root / "references").glob("*.md")) + list((root / "docs").glob("*.md")) + list((root / "agents").glob("*.md")):
        text = markdown.read_text(encoding="utf-8")
        for link in _extract_links(text):
            target = link.split("#", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            if target.startswith("{{") or target.startswith("<"):
                continue
            if target.upper() in {"URL", "LINK", "PATH", "FILE", "TARGET"} or target.startswith(("path/to/", "/path/to/")):
                continue
            resolved = (markdown.parent / target).resolve()
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                broken.append(f"{markdown.relative_to(root)} -> {link} (escapes package)")
                continue
            if not resolved.exists():
                broken.append(f"{markdown.relative_to(root)} -> {link}")
    record("internal links", not broken, "; ".join(broken[:8]))

    # JSON syntax
    json_errors = []
    json_files = list(root.glob("**/*.json"))
    for path in json_files:
        if ".git" in path.parts:
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            json_errors.append(f"{path.relative_to(root)}: {exc}")
    record("json syntax", not json_errors, "; ".join(json_errors[:5]))

    # Schemas
    schema_errors = []
    for name in (
        "knowledge-entry.schema.json",
        "design-dna.schema.json",
        "project-profile.schema.json",
        "reference-manifest.schema.json",
    ):
        path = root / "knowledge" / "schema" / name
        if not path.is_file():
            continue
        try:
            schema = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            schema_errors.append(f"{name}: {exc}")
            continue
        if schema.get("type") != "object":
            schema_errors.append(f"{name}: root type must be object")
        if not schema.get("title"):
            schema_errors.append(f"{name}: missing title")
    record("schemas", not schema_errors, "; ".join(schema_errors))

    # Knowledge entries
    sys.path.insert(0, str(root / "scripts"))
    try:
        from asdi.knowledge import KnowledgeBase
        from asdi.benchmark import load_scenarios, validate_scenarios
        from asdi import dna as dna_module
    except Exception as exc:  # pragma: no cover - import failure is fatal
        record("python package import", False, str(exc))
        return {
            "ok": False,
            "root": str(root),
            "checks": checks,
            "failures": failures + [f"python package import: {exc}"],
            "warnings": warnings,
        }
    record("python package import", True)

    kb = KnowledgeBase(root / "knowledge")
    problems = kb.validate_all()
    record("knowledge entries", not problems, "; ".join(problems[:5]))

    stats = kb.stats()
    record("knowledge populated", stats["total"] >= 20, f"{stats['total']} entries")

    index_path = root / "knowledge" / "index" / "index.json"
    if index_path.is_file():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
            indexed = index.get("counts", {}).get("total")
            record(
                "knowledge index",
                indexed == stats["total"],
                f"index has {indexed}, filesystem has {stats['total']} (run 'asdi knowledge index')",
            )
        except json.JSONDecodeError as exc:
            record("knowledge index", False, str(exc))

    # DNA schema loadable by engine
    try:
        dna_schema = dna_module._schema()
        record("design dna schema", dna_schema.get("title") == "ASDI Design DNA Profile")
    except Exception as exc:
        record("design dna schema", False, str(exc))

    # Benchmark scenarios
    scenarios_path = root / "benchmarks" / "scenarios.json"
    if scenarios_path.is_file():
        try:
            scenarios = load_scenarios(scenarios_path)
            scenario_errors = validate_scenarios(scenarios)
            record("benchmark scenarios", not scenario_errors, "; ".join(scenario_errors[:5]))
            record("benchmark coverage", len(scenarios) >= 10, f"{len(scenarios)} scenarios")
        except Exception as exc:
            record("benchmark scenarios", False, str(exc))

    # CLI builds
    try:
        from asdi.cli import build_parser

        parser = build_parser()
        record("cli parser", parser.prog == "asdi")
    except Exception as exc:
        record("cli parser", False, str(exc))

    # Secret scan (excluding tests and the validator itself)
    secret_hits = []
    for folder in SECRET_SCAN_DIRS:
        base = root / folder
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".zip", ".sqlite"):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for pattern in SECRET_PATTERNS:
                if pattern.search(text):
                    secret_hits.append(str(path.relative_to(root)))
                    break
    record("no embedded secrets", not secret_hits, ", ".join(sorted(set(secret_hits))[:5]))

    # Agent adapter coverage
    adapter_text = ""
    for name in ("claude-code.md", "gemini-cli.md", "opencode.md", "generic.md"):
        path = root / "agents" / name
        if path.is_file():
            adapter_text += path.read_text(encoding="utf-8").lower()
    record(
        "agent adapters mention fallbacks",
        all(word in adapter_text for word in ("vision", "browser", "filesystem", "terminal")),
        "adapters must describe capability fallbacks",
    )

    return {
        "ok": not failures,
        "root": str(root),
        "checks": checks,
        "failures": failures,
        "warnings": warnings,
        "generated": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).replace(microsecond=0).isoformat(),
    }


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    root = Path(argv[0]) if argv else Path(__file__).resolve().parents[1]
    result = validate_package(root)
    if result["ok"]:
        print("VALIDATION PASSED")
        print(f"Skill: {result['root']}")
        print(f"Checks: {len(result['checks'])}")
        if result["warnings"]:
            print(f"Warnings: {len(result['warnings'])}")
            for warning in result["warnings"][:10]:
                print(f"- {warning}")
        return 0
    print("VALIDATION FAILED")
    for failure in result["failures"]:
        print(f"- {failure}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
