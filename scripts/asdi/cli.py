"""Command-line interface for the ASDI toolkit.

Every command is local and deterministic. Commands that would require network,
vision, or rendering say so explicitly instead of simulating the capability.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import SCHEMA_VERSION, __version__
from . import antislop, benchmark, dna, knowledge, profiles, references, research, tokens, workflows
from . import security as security_module
from .knowledge_sqlite import KnowledgeSqliteIndex, SqliteUnavailable
from .util import PathSafetyError, dump_data, dumps_yaml, load_data, now_iso

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KNOWLEDGE = PACKAGE_ROOT / "knowledge"


class CliError(RuntimeError):
    pass


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _read_value(value: str | None, *, allow_stdin: bool = True) -> Any:
    if value is None:
        return None
    if value == "-" and allow_stdin:
        return json.loads(sys.stdin.read())
    path = Path(value)
    if path.is_file():
        return load_data(path)
    return json.loads(value)


def _read_text(value: str | None) -> str:
    if value == "-":
        return sys.stdin.read()
    path = Path(value)
    if path.is_file():
        return path.read_text(encoding="utf-8")
    return value or ""


def _emit(data: Any, fmt: str = "json", out: str | None = None) -> None:
    if fmt == "yaml":
        text = dumps_yaml(data) + "\n"
    elif fmt == "markdown":
        if isinstance(data, str):
            text = data
        else:
            raise CliError("markdown output requires a rendered string")
    else:
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if out:
        target = Path(out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"wrote {target}")
    else:
        sys.stdout.write(text)


def _antislop_markdown(report: dict[str, Any]) -> str:
    summary = report.get("summary", {})
    lines = [
        f"# Anti-slop report — {report.get('inventory', {}).get('name', 'untitled')}",
        "",
        f"- Findings: {summary.get('total', 0)} "
        f"(actionable {summary.get('actionable', 0)}, suppressed {summary.get('suppressed', 0)})",
        f"- Highest severity: **{summary.get('highest', 'none')}**",
        "",
    ]
    for finding in report.get("findings", []):
        lines.append(
            f"## {finding['rule']} — {finding['title']} "
            f"({finding['severity']}{', suppressed' if finding['suppressed'] else ''})"
        )
        lines.extend(
            [
                f"- Component: `{finding['component']}`",
                f"- Evidence: {finding['evidence']}",
                f"- Why: {finding['reason']}",
                f"- Fix: {finding['suggestion']}",
                f"- Confidence: {finding['confidence']}",
            ]
        )
        if finding.get("context_note"):
            lines.append(f"- Context: {finding['context_note']}")
        lines.append("")
    if report.get("limitations"):
        lines.extend(["## Limitations", ""] + [f"- {item}" for item in report["limitations"]])
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Knowledge commands
# --------------------------------------------------------------------------

def cmd_knowledge(args: argparse.Namespace) -> int:
    root = Path(args.root)
    kb = knowledge.KnowledgeBase(root)
    action = args.action
    if action == "add":
        entry = _read_value(args.entry)
        if not isinstance(entry, dict):
            raise CliError("--entry must be a JSON object or a file containing one")
        result = kb.add(entry, overwrite=args.overwrite, allow_duplicate=args.allow_duplicate)
        _emit(result, args.format, args.out)
    elif action == "list":
        entries = [
            {
                "id": entry_id,
                "title": entry.get("title"),
                "category": entry.get("category"),
                "tags": entry.get("tags"),
                "confidence": entry.get("confidence"),
                "status": entry.get("status"),
                "scope": entry.get("scope"),
                "project": entry.get("project"),
            }
            for entry_id, entry in sorted(kb.load_all(include_deprecated=args.include_deprecated).items())
        ]
        if args.category:
            entries = [e for e in entries if e["category"] == args.category]
        _emit(entries, args.format, args.out)
    elif action == "search":
        query = args.query_text if args.query_text is not None else args.query
        results = kb.search(
            query,
            category=args.category,
            tags=args.tags.split(",") if args.tags else None,
            platform=args.platform,
            include_deprecated=args.include_deprecated,
            limit=args.limit,
        )
        _emit(results, args.format, args.out)
    elif action == "get":
        entry = kb.get(args.id)
        if entry is None:
            raise CliError(f"unknown entry: {args.id}")
        _emit({k: v for k, v in entry.items() if not k.startswith("_")}, args.format, args.out)
    elif action == "update":
        changes = _read_value(args.changes)
        if not isinstance(changes, dict):
            raise CliError("--changes must be a JSON object")
        _emit(kb.update(args.id, changes), args.format, args.out)
    elif action == "remove":
        _emit(kb.remove(args.id, hard=args.hard), args.format, args.out)
    elif action == "index":
        _emit(kb.rebuild_index(), args.format, args.out)
    elif action == "validate":
        problems = kb.validate_all()
        if problems:
            print(f"KNOWLEDGE INVALID ({len(problems)} problems)")
            for problem in problems:
                print(f"- {problem}")
            return 1
        print(f"KNOWLEDGE VALID ({kb.stats()['total']} entries)")
    elif action == "stats":
        _emit(kb.stats(), args.format, args.out)
    elif action == "export":
        path = kb.export_bundle(args.out or "knowledge-bundle.json", categories=args.categories.split(",") if args.categories else None)
        print(f"exported {path}")
    elif action == "import":
        _emit(
            kb.import_bundle(args.file, authorize_reuse=args.authorize_reuse, project=args.project),
            args.format,
            args.out,
        )
    elif action == "sqlite":
        try:
            index = KnowledgeSqliteIndex(args.db)
            try:
                _emit(index.rebuild(root), args.format, args.out)
            finally:
                index.close()
        except SqliteUnavailable as exc:
            raise CliError(f"SQLite unavailable: {exc}") from exc
    else:
        raise CliError(f"unknown knowledge action: {action}")
    return 0


# --------------------------------------------------------------------------
# DNA commands
# --------------------------------------------------------------------------

def cmd_dna(args: argparse.Namespace) -> int:
    action = args.action
    if action == "new":
        sources = []
        for spec in args.source or []:
            parts = spec.split(":", 2)
            if len(parts) < 2:
                raise CliError("--source format is id:kind[:title]")
            ref = {"id": parts[0], "kind": parts[1]}
            if len(parts) > 2:
                ref["title"] = parts[2]
            sources.append(ref)
        context = _read_value(args.context) if args.context else None
        profile = dna.blank_profile(args.name, sources, context)
        errors = dna.validate(profile)
        if errors:
            raise CliError("\n".join(errors))
        _emit(profile, args.format, args.out)
    elif action == "from-observations":
        observations = _read_value(args.observations)
        if not isinstance(observations, list):
            raise CliError("--observations must be a JSON list")
        sources = _read_value(args.sources) if args.sources else []
        context = _read_value(args.context) if args.context else None
        profile = dna.from_observations(args.name, observations, sources, context)
        errors = dna.validate(profile)
        if errors:
            raise CliError("invalid profile:\n- " + "\n- ".join(errors))
        _emit(profile, args.format, args.out)
    elif action == "validate":
        profile = _read_value(args.input)
        errors = dna.validate(profile)
        if errors:
            print(f"DNA INVALID ({len(errors)} problems)")
            for error in errors:
                print(f"- {error}")
            return 1
        print("DNA VALID")
    elif action == "merge":
        loaded = [_read_value(path) for path in args.inputs]
        result = dna.merge(loaded, strategy=args.strategy, name=args.name)
        _emit(result["profile"] if args.profile_only else result, args.format, args.out)
        return 2 if result["blocked"] else 0
    elif action == "compare":
        left = _read_value(args.left)
        right = _read_value(args.right)
        _emit(dna.compare(left, right), args.format, args.out)
    elif action == "adapt":
        profile = _read_value(args.input)
        constraints = _read_value(args.constraints)
        if not isinstance(constraints, dict):
            raise CliError("--constraints must be a JSON object")
        result = dna.adapt(profile, constraints)
        _emit(result, args.format, args.out)
    elif action == "summarize":
        _emit(dna.summarize(_read_value(args.input)), args.format, args.out)
    elif action == "confidence":
        _emit(dna.assess_confidence(_read_value(args.input)), args.format, args.out)
    elif action == "export":
        profile = _read_value(args.input)
        errors = dna.validate(profile)
        if errors:
            raise CliError("cannot export invalid profile:\n- " + "\n- ".join(errors))
        if args.out:
            dump_data(Path(args.out), profile, args.format)
            print(f"wrote {args.out}")
        else:
            _emit(profile, args.format, None)
    else:
        raise CliError(f"unknown dna action: {action}")
    return 0


# --------------------------------------------------------------------------
# Reference commands
# --------------------------------------------------------------------------

def cmd_references(args: argparse.Namespace) -> int:
    action = args.action
    if action == "init":
        collection = references.ReferenceCollection.init(
            args.root, args.collection, args.project, notes=args.notes or "", exist_ok=args.exist_ok
        )
        _emit(collection.summary(), args.format, args.out)
        return 0
    collection = references.ReferenceCollection(args.root)
    if action == "add":
        result = collection.add_file(
            args.file,
            kind=args.kind,
            title=args.title,
            attribution=args.attribution or "",
            license=args.license or "",
            permission=args.permission,
            tags=args.tags.split(",") if args.tags else None,
            copy_external=args.copy_external,
            allow_duplicate=args.allow_duplicate,
        )
        _emit(result, args.format, args.out)
    elif action == "add-url":
        _emit(
            collection.add_url(
                args.url,
                title=args.title,
                attribution=args.attribution or "",
                license=args.license or "",
                permission=args.permission,
                accessed=args.accessed,
                tags=args.tags.split(",") if args.tags else None,
                notes=args.notes or "",
            ),
            args.format,
            args.out,
        )
    elif action == "add-text":
        content = _read_text(args.file)
        _emit(
            collection.add_text(
                content,
                title=args.title,
                kind=args.kind,
                attribution=args.attribution or "",
                permission=args.permission,
                tags=args.tags.split(",") if args.tags else None,
            ),
            args.format,
            args.out,
        )
    elif action == "list":
        _emit(
            collection.list(
                kind=args.kind,
                status=args.status,
                tags=args.tags.split(",") if args.tags else None,
            ),
            args.format,
            args.out,
        )
    elif action == "review":
        _emit(collection.review(args.id, args.status, args.reason or ""), args.format, args.out)
    elif action == "verify":
        result = collection.verify()
        _emit(result, args.format, args.out)
        return 0 if result["ok"] else 1
    elif action == "summary":
        _emit(collection.summary(), args.format, args.out)
    elif action == "export":
        path = collection.export_manifest(args.out or "manifest-export.json")
        print(f"wrote {path}")
    elif action == "remove":
        _emit(collection.remove(args.id, delete_file=args.delete_file), args.format, args.out)
    elif action == "link-dna":
        _emit(collection.link_dna(args.id, args.path), args.format, args.out)
    elif action == "read":
        sys.stdout.write(collection.read_entry_text(args.id))
    elif action == "validate":
        errors = collection.validate()
        if errors:
            print("REFERENCE MANIFEST INVALID")
            for error in errors:
                print(f"- {error}")
            return 1
        print("REFERENCE MANIFEST VALID")
    else:
        raise CliError(f"unknown references action: {action}")
    return 0


# --------------------------------------------------------------------------
# Anti-slop commands
# --------------------------------------------------------------------------

def cmd_antislop(args: argparse.Namespace) -> int:
    context = _read_value(args.context) if args.context else {}
    if not isinstance(context, dict):
        raise CliError("--context must be a JSON object")
    if args.input == "-":
        text = sys.stdin.read()
        if text.lstrip().startswith(("{", "[")):
            report = antislop.analyze_descriptor(json.loads(text), context)
        else:
            report = antislop.analyze_source(text, context)
    else:
        path = Path(args.input)
        if not path.exists():
            raise CliError(f"input not found: {path}")
        if path.suffix.lower() == ".json":
            report = antislop.analyze_descriptor(load_data(path), context)
        else:
            report = antislop.analyze_source(path.read_text(encoding="utf-8"), context)
    if args.format == "markdown":
        _emit(_antislop_markdown(report), "markdown", args.out)
    else:
        _emit(report, args.format, args.out)
    return 0


# --------------------------------------------------------------------------
# Benchmark commands
# --------------------------------------------------------------------------

def cmd_benchmark(args: argparse.Namespace) -> int:
    action = args.action
    if action == "evaluate":
        evaluation = _read_value(args.input)
        result = benchmark.evaluate(evaluation)
        if args.format == "markdown":
            _emit(benchmark.to_markdown(result), "markdown", args.out)
        else:
            _emit(result, args.format, args.out)
        return 0
    if action == "compare":
        before = _read_value(args.before)
        after = _read_value(args.after)
        comparison = benchmark.compare(before, after, regression_threshold=args.threshold)
        if args.format == "markdown":
            _emit(benchmark.to_comparison_markdown(comparison), "markdown", args.out)
        else:
            _emit(comparison, args.format, args.out)
        return 0
    if action == "distinctness":
        directions = _read_value(args.input)
        if not isinstance(directions, list):
            raise CliError("--input must be a JSON list of {scenario, direction}")
        _emit(benchmark.evaluate_distinctness(directions, threshold=args.threshold), args.format, args.out)
        return 0
    if action == "scenarios":
        scenarios = benchmark.load_scenarios(args.file)
        errors = benchmark.validate_scenarios(scenarios)
        if errors:
            print(f"SCENARIOS INVALID ({len(errors)})")
            for error in errors:
                print(f"- {error}")
            return 1
        _emit(
            {
                "file": str(args.file),
                "count": len(scenarios),
                "scenarios": [
                    {"id": s["id"], "name": s["name"], "product_type": s["product_type"], "platform": s["platform"]}
                    for s in scenarios
                ],
            },
            args.format,
            args.out,
        )
        return 0
    raise CliError(f"unknown benchmark action: {action}")


# --------------------------------------------------------------------------
# Token commands
# --------------------------------------------------------------------------

def cmd_tokens(args: argparse.Namespace) -> int:
    spec = _read_value(args.input)
    if not isinstance(spec, dict):
        raise CliError("--input must be a design-system specification object")
    if args.action == "validate":
        result = tokens.validate(spec)
        payload = {"errors": result["errors"], "warnings": result["warnings"], "checks": result["checks"]}
        _emit(payload, args.format, args.out)
        return 0 if not result["errors"] else 1
    if args.action == "build":
        built = tokens.build(spec)
        if args.outdir:
            bundle = tokens.write_bundle(spec, args.outdir)
            print(json.dumps({"files": bundle["files"], "valid": bundle["built"]["valid"]}, indent=2))
        else:
            _emit(built, args.format, args.out)
        return 0 if built["valid"] else 1
    if args.action == "css":
        _emit(tokens.export_css(tokens.build(spec)), "markdown", args.out)
        return 0
    if args.action == "scss":
        _emit(tokens.export_scss(tokens.build(spec)), "markdown", args.out)
        return 0
    if args.action == "tailwind":
        _emit(tokens.export_tailwind(tokens.build(spec)), "markdown", args.out)
        return 0
    if args.action == "markdown":
        _emit(tokens.export_markdown(tokens.build(spec)), "markdown", args.out)
        return 0
    raise CliError(f"unknown tokens action: {args.action}")


# --------------------------------------------------------------------------
# Profile commands
# --------------------------------------------------------------------------

def cmd_profile(args: argparse.Namespace) -> int:
    store = profiles.ProfileStore(args.root)
    action = args.action
    if action == "create":
        if not args.id or not args.name:
            raise CliError("profile create requires --id and --name")
        profile = profiles.blank_profile(
            args.id,
            args.name,
            description=args.description or "",
            product_type=args.product_type or "unknown",
            platforms=args.platforms.split(",") if args.platforms else [],
            audience=args.audience or "",
        )
        if args.accessibility:
            profile["constraints"]["accessibility"] = args.accessibility
        if args.framework:
            profile["constraints"]["framework"] = args.framework
        path = store.create(profile, overwrite=args.overwrite)
        _emit({"created": str(path), "profile": profile}, args.format, args.out)
    elif action == "list":
        _emit(store.list(), args.format, args.out)
    elif action == "show":
        _emit(store.load(args.id), args.format, args.out)
    elif action == "update":
        changes = _read_value(args.changes)
        if not isinstance(changes, dict):
            raise CliError("--changes must be a JSON object")
        _emit(store.update(args.id, changes), args.format, args.out)
    elif action == "decision":
        _emit(
            store.add_decision(
                args.id,
                args.decision,
                args.rationale,
                alternatives=args.alternatives.split(",") if args.alternatives else [],
                supersedes=args.supersedes,
            ),
            args.format,
            args.out,
        )
    elif action == "reference":
        _emit(
            store.add_reference(
                args.id,
                approved=args.approve,
                reference_id=args.ref_id,
                title=args.title,
                source=args.source or "",
                why=args.why or "",
                permission=args.permission,
                reason=args.reason or "",
            ),
            args.format,
            args.out,
        )
    elif action == "dna":
        _emit(
            store.attach_dna(
                args.id,
                summary=args.summary,
                profile_path=args.profile_path,
                confidence=args.confidence,
            ),
            args.format,
            args.out,
        )
    elif action == "export":
        path = store.export(args.id, args.out or f"{args.id}.{args.format}", args.format)
        print(f"wrote {path}")
    elif action == "import":
        profile = store.import_profile(args.file, new_project_id=args.new_id, overwrite=args.overwrite)
        _emit({"imported": profile["project"]["id"]}, args.format, args.out)
    elif action == "delete":
        _emit(store.delete(args.id, confirm=args.confirm), args.format, args.out)
    elif action == "sharing":
        _emit(profiles.scan_profile_for_sharing(store.load(args.id)), args.format, args.out)
    else:
        raise CliError(f"unknown profile action: {action}")
    return 0


# --------------------------------------------------------------------------
# Workflow commands
# --------------------------------------------------------------------------

def cmd_workflow(args: argparse.Namespace) -> int:
    if args.action == "list":
        _emit(workflows.list_workflows(primary_only=args.primary_only), args.format, args.out)
    elif args.action == "show":
        _emit(workflows.get(args.id), args.format, args.out)
    elif args.action == "select":
        caps = args.capabilities.split(",") if args.capabilities else None
        _emit(workflows.select(args.request, capabilities=caps), args.format, args.out)
    elif args.action == "capabilities":
        _emit(workflows.capability_matrix(), args.format, args.out)
    else:
        raise CliError(f"unknown workflow action: {args.action}")
    return 0


# --------------------------------------------------------------------------
# Research commands
# --------------------------------------------------------------------------

def cmd_research(args: argparse.Namespace) -> int:
    action = args.action
    if action == "plan":
        _emit(research.plan(args.question, args.context or "", args.product_type or ""), args.format, args.out)
        return 0
    if action == "new":
        log = research.new_log(args.question, args.context or "")
        if args.out:
            research.save(log, args.out)
            print(f"wrote {args.out}")
        else:
            _emit(log, args.format, None)
        return 0
    log = research.load(args.log)
    if action == "add-source":
        _emit(
            research.add_source(
                log,
                title=args.title,
                url=args.url,
                accessed=args.accessed,
                source_type=args.source_type,
                notes=args.notes or "",
            ),
            args.format,
            args.out,
        )
    elif action == "add-observation":
        _emit(
            research.add_observation(
                log,
                args.source,
                statement=args.statement,
                kind=args.kind,
                confidence=args.confidence,
                relevance=args.relevance,
                evidence=args.evidence or "",
            ),
            args.format,
            args.out,
        )
    elif action == "add-principle":
        _emit(
            research.add_principle(
                log,
                principle=args.principle,
                source_ids=args.sources.split(","),
                applicability=args.applicability,
                confidence=args.confidence,
            ),
            args.format,
            args.out,
        )
    elif action == "assess":
        _emit(research.assess(log), args.format, args.out)
    elif action == "export":
        text = research.to_markdown(log)
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"wrote {args.out}")
        else:
            sys.stdout.write(text)
    else:
        raise CliError(f"unknown research action: {action}")
    if action.startswith("add-"):
        research.save(log, args.log)
    return 0


# --------------------------------------------------------------------------
# Security and validation
# --------------------------------------------------------------------------

def cmd_security(args: argparse.Namespace) -> int:
    if args.action == "scan-file":
        result = security_module.scan_file(Path(args.path))
    elif args.action == "scan-text":
        result = security_module.scan_text(_read_text(args.input), source="stdin")
    else:
        raise CliError(f"unknown security action: {args.action}")
    _emit(result, args.format, args.out)
    return 0 if result.get("clean") else 2


def cmd_validate(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(PACKAGE_ROOT / "scripts"))
    from validate_skill import validate_package

    result = validate_package(PACKAGE_ROOT)
    _emit(result, args.format, args.out)
    return 0 if result["ok"] else 1


def cmd_doctor(args: argparse.Namespace) -> int:
    import importlib.util
    import platform

    try:
        import yaml  # noqa: F401

        pyyaml = True
    except Exception:
        pyyaml = False
    report = {
        "asdi_version": __version__,
        "schema_version": SCHEMA_VERSION,
        "python": platform.python_version(),
        "platform": platform.system(),
        "package_root": str(PACKAGE_ROOT),
        "knowledge_root": str(DEFAULT_KNOWLEDGE),
        "pyyaml_available": pyyaml,
        "yaml_fallback": "built-in subset parser",
        "sqlite3_available": importlib.util.find_spec("sqlite3") is not None,
        "network_access": "not attempted by design",
        "vision": "provided by host agent, not by this package",
        "browser": "provided by host agent, not by this package",
        "commands": "knowledge, dna, references, antislop, benchmark, tokens, profile, workflow, research, security, validate",
        "generated": now_iso(),
    }
    _emit(report, args.format, args.out)
    return 0


# --------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="asdi",
        description="Anti-Slop Design Intelligence toolkit (local, stdlib-only).",
    )
    parser.add_argument("--version", action="version", version=f"ASDI {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # knowledge
    kn = subparsers.add_parser("knowledge", help="manage the design knowledge base")
    kn.add_argument("action", choices=["add", "list", "search", "get", "update", "remove", "index", "validate", "stats", "export", "import", "sqlite"])
    kn.add_argument("query_text", nargs="?", default=None, help="search text (alternative to --query)")
    kn.add_argument("--root", default=str(DEFAULT_KNOWLEDGE))
    kn.add_argument("--entry")
    kn.add_argument("--changes")
    kn.add_argument("--id")
    kn.add_argument("--query", default="")
    kn.add_argument("--category")
    kn.add_argument("--tags")
    kn.add_argument("--platform")
    kn.add_argument("--limit", type=int, default=10)
    kn.add_argument("--categories")
    kn.add_argument("--file")
    kn.add_argument("--project")
    kn.add_argument("--db", default="knowledge-index.sqlite")
    kn.add_argument("--include-deprecated", action="store_true")
    kn.add_argument("--overwrite", action="store_true")
    kn.add_argument("--allow-duplicate", action="store_true")
    kn.add_argument("--hard", action="store_true")
    kn.add_argument("--authorize-reuse", action="store_true")
    kn.add_argument("--format", default="json", choices=["json", "yaml"])
    kn.add_argument("--out")
    kn.set_defaults(func=cmd_knowledge)

    # dna
    dn = subparsers.add_parser("dna", help="Design DNA profiles")
    dn.add_argument("action", choices=["new", "from-observations", "validate", "merge", "compare", "adapt", "summarize", "confidence", "export"])
    dn.add_argument("--name")
    dn.add_argument("--source", action="append")
    dn.add_argument("--sources")
    dn.add_argument("--observations")
    dn.add_argument("--context")
    dn.add_argument("--input")
    dn.add_argument("--inputs", nargs="+")
    dn.add_argument("--left")
    dn.add_argument("--right")
    dn.add_argument("--constraints")
    dn.add_argument("--strategy", default="primary", choices=["primary", "consensus", "strict"])
    dn.add_argument("--profile-only", action="store_true")
    dn.add_argument("--format", default="json", choices=["json", "yaml"])
    dn.add_argument("--out")
    dn.set_defaults(func=cmd_dna)

    # references
    rf = subparsers.add_parser("references", help="reference collections")
    rf.add_argument("action", choices=["init", "add", "add-url", "add-text", "list", "review", "verify", "summary", "export", "remove", "link-dna", "read", "validate"])
    rf.add_argument("--root", required=True)
    rf.add_argument("--collection")
    rf.add_argument("--project")
    rf.add_argument("--notes")
    rf.add_argument("--exist-ok", action="store_true")
    rf.add_argument("--file")
    rf.add_argument("--url")
    rf.add_argument("--kind", default="screenshot", choices=list(references.KINDS))
    rf.add_argument("--title")
    rf.add_argument("--attribution")
    rf.add_argument("--license")
    rf.add_argument("--permission", default="unknown", choices=list(references.PERMISSIONS))
    rf.add_argument("--tags")
    rf.add_argument("--accessed")
    rf.add_argument("--id")
    rf.add_argument("--status", choices=["approved", "rejected", "pending"])
    rf.add_argument("--reason")
    rf.add_argument("--path")
    rf.add_argument("--copy-external", action="store_true")
    rf.add_argument("--allow-duplicate", action="store_true")
    rf.add_argument("--delete-file", action="store_true")
    rf.add_argument("--format", default="json", choices=["json", "yaml"])
    rf.add_argument("--out")
    rf.set_defaults(func=cmd_references)

    # antislop
    an = subparsers.add_parser("antislop", help="detect generic design patterns")
    an.add_argument("input")
    an.add_argument("--context")
    an.add_argument("--format", default="json", choices=["json", "markdown"])
    an.add_argument("--out")
    an.set_defaults(func=cmd_antislop)

    # benchmark
    bm = subparsers.add_parser("benchmark", help="weighted evaluation and regression")
    bm.add_argument("action", choices=["evaluate", "compare", "distinctness", "scenarios"])
    bm.add_argument("--input")
    bm.add_argument("--before")
    bm.add_argument("--after")
    bm.add_argument("--file")
    bm.add_argument("--threshold", type=float, default=0.5)
    bm.add_argument("--format", default="json", choices=["json", "markdown"])
    bm.add_argument("--out")
    bm.set_defaults(func=cmd_benchmark)

    # tokens
    tk = subparsers.add_parser("tokens", help="design-system token generation")
    tk.add_argument("action", choices=["build", "validate", "css", "scss", "tailwind", "markdown"])
    tk.add_argument("--input", required=True)
    tk.add_argument("--outdir")
    tk.add_argument("--format", default="json", choices=["json", "yaml"])
    tk.add_argument("--out")
    tk.set_defaults(func=cmd_tokens)

    # profile
    pf = subparsers.add_parser("profile", help="project design memory")
    pf.add_argument("action", choices=["create", "list", "show", "update", "decision", "reference", "dna", "export", "import", "delete", "sharing"])
    pf.add_argument("--root", default="design-profiles")
    pf.add_argument("--id")
    pf.add_argument("--name")
    pf.add_argument("--description")
    pf.add_argument("--product-type")
    pf.add_argument("--platforms")
    pf.add_argument("--audience")
    pf.add_argument("--accessibility", choices=["strict", "standard", "unspecified"])
    pf.add_argument("--framework")
    pf.add_argument("--changes")
    pf.add_argument("--decision")
    pf.add_argument("--rationale")
    pf.add_argument("--alternatives")
    pf.add_argument("--supersedes")
    pf.add_argument("--approve", action="store_true")
    pf.add_argument("--reject", action="store_true")
    pf.add_argument("--ref-id")
    pf.add_argument("--title")
    pf.add_argument("--source")
    pf.add_argument("--why")
    pf.add_argument("--permission", default="unknown", choices=list(references.PERMISSIONS))
    pf.add_argument("--reason")
    pf.add_argument("--summary")
    pf.add_argument("--profile-path")
    pf.add_argument("--confidence", default="low", choices=["low", "medium", "high"])
    pf.add_argument("--file")
    pf.add_argument("--new-id")
    pf.add_argument("--confirm", action="store_true")
    pf.add_argument("--overwrite", action="store_true")
    pf.add_argument("--format", default="json", choices=["json", "yaml"])
    pf.add_argument("--out")
    pf.set_defaults(func=cmd_profile)

    # workflow
    wf = subparsers.add_parser("workflow", help="workflow registry and selection")
    wf.add_argument("action", choices=["list", "show", "select", "capabilities"])
    wf.add_argument("--id")
    wf.add_argument("--request")
    wf.add_argument("--capabilities")
    wf.add_argument("--primary-only", action="store_true")
    wf.add_argument("--format", default="json", choices=["json", "yaml"])
    wf.add_argument("--out")
    wf.set_defaults(func=cmd_workflow)

    # research
    rs = subparsers.add_parser("research", help="optional research log")
    rs.add_argument("action", choices=["plan", "new", "add-source", "add-observation", "add-principle", "assess", "export"])
    rs.add_argument("--question", default="")
    rs.add_argument("--context")
    rs.add_argument("--product-type")
    rs.add_argument("--log")
    rs.add_argument("--title")
    rs.add_argument("--url")
    rs.add_argument("--accessed")
    rs.add_argument("--source-type", default="unknown", choices=list(research.SOURCE_TYPES))
    rs.add_argument("--notes")
    rs.add_argument("--source")
    rs.add_argument("--statement")
    rs.add_argument("--kind", default="observed", choices=["observed", "interpretation"])
    rs.add_argument("--confidence", default="medium", choices=["low", "medium", "high"])
    rs.add_argument("--relevance", type=float)
    rs.add_argument("--evidence")
    rs.add_argument("--principle")
    rs.add_argument("--sources")
    rs.add_argument("--applicability")
    rs.add_argument("--format", default="json", choices=["json", "yaml"])
    rs.add_argument("--out")
    rs.set_defaults(func=cmd_research)

    # security
    sc = subparsers.add_parser("security", help="scan untrusted content")
    sc.add_argument("action", choices=["scan-file", "scan-text"])
    sc.add_argument("--path")
    sc.add_argument("--input")
    sc.add_argument("--format", default="json", choices=["json", "yaml"])
    sc.add_argument("--out")
    sc.set_defaults(func=cmd_security)

    # validate / doctor
    va = subparsers.add_parser("validate", help="validate the whole package")
    va.add_argument("--format", default="json", choices=["json", "yaml"])
    va.add_argument("--out")
    va.set_defaults(func=cmd_validate)

    dr = subparsers.add_parser("doctor", help="environment and capability report")
    dr.add_argument("--format", default="json", choices=["json", "yaml"])
    dr.add_argument("--out")
    dr.set_defaults(func=cmd_doctor)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (CliError, knowledge.KnowledgeError, dna.DnaError, references.ReferenceError,
            profiles.ProfileError, benchmark.BenchmarkError, tokens.DesignSystemError,
            PathSafetyError, ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
