"""Filesystem knowledge base for ASDI.

Entries live as JSON (or YAML) files under ``knowledge/<category>/`` and are
validated against ``knowledge/schema/knowledge-entry.schema.json``. An index
under ``knowledge/index/index.json`` is generated, never hand-edited.

The knowledge base is deliberately plain files: it works with no database, is
diffable in version control, and can be read by any agent that can read files.
An optional SQLite cache is provided in ``knowledge_sqlite.py`` for large
collections; the filesystem remains the source of truth.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from . import SCHEMA_VERSION
from .schema import validate as schema_validate
from .security import contains_secret, scan_text
from .util import (
    content_hash,
    dump_data,
    load_data,
    now_iso,
    safe_join,
    slugify,
)

CATEGORIES = (
    "principles",
    "typography",
    "layout",
    "color",
    "interaction",
    "accessibility",
    "components",
    "industries",
    "platforms",
    "patterns",
)

_SCOPE_FIELDS = {"created", "updated", "checksum"}


class KnowledgeError(ValueError):
    """Raised for invalid knowledge entries or operations."""


def _tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", str(text).lower()) if len(t) > 1}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _clean(entry: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in entry.items() if not str(k).startswith("_")}


def entry_checksum(entry: dict[str, Any]) -> str:
    payload = {k: v for k, v in _clean(entry).items() if k not in _SCOPE_FIELDS}
    return content_hash(payload)


class KnowledgeBase:
    def __init__(self, root: Path | str):
        self.root = Path(root)
        self.schema_path = self.root / "schema" / "knowledge-entry.schema.json"
        self.index_path = self.root / "index" / "index.json"
        if not self.schema_path.is_file():
            raise KnowledgeError(f"knowledge schema not found: {self.schema_path}")
        self.schema = json.loads(self.schema_path.read_text(encoding="utf-8"))

    # -- reading ---------------------------------------------------------
    def _entry_paths(self) -> list[Path]:
        paths: list[Path] = []
        for category in CATEGORIES:
            folder = self.root / category
            if not folder.is_dir():
                continue
            for pattern in ("*.json", "*.yaml", "*.yml"):
                paths.extend(sorted(folder.glob(pattern)))
        return sorted(paths)

    def _read_entry(self, path: Path) -> dict[str, Any]:
        data = load_data(path)
        if not isinstance(data, dict):
            raise KnowledgeError(f"{path}: entry must be a mapping, got {type(data).__name__}")
        return data

    def load_all(self, include_deprecated: bool = True) -> dict[str, dict[str, Any]]:
        entries: dict[str, dict[str, Any]] = {}
        for path in self._entry_paths():
            entry = self._read_entry(path)
            entry_id = entry.get("id")
            if not isinstance(entry_id, str):
                raise KnowledgeError(f"{path}: entry has no string id")
            if entry_id in entries:
                raise KnowledgeError(f"duplicate entry id {entry_id!r} in {path}")
            entry["_path"] = str(path.relative_to(self.root))
            if include_deprecated or entry.get("status") == "active":
                entries[entry_id] = entry
        return entries

    def get(self, entry_id: str) -> dict[str, Any] | None:
        for path in self._entry_paths():
            if path.stem == entry_id:
                return self._read_entry(path)
        return None

    # -- validation ------------------------------------------------------
    def validate_entry(self, entry: dict[str, Any]) -> list[str]:
        entry = _clean(entry)
        errors = schema_validate(entry, self.schema)
        if entry.get("scope") == "project" and not entry.get("project"):
            errors.append("$.project: project-scoped entries must name a project")
        if entry.get("scope") != "project" and entry.get("project"):
            errors.append("$.project: only project-scoped entries may set a project")
        text = " ".join(
            [str(entry.get("title", "")), str(entry.get("statement", ""))]
            + [str(x) for x in entry.get("guidance", []) or []]
        )
        if contains_secret(text):
            errors.append("$: entry contains what appears to be a credential; remove it")
        scan = scan_text(text, source=str(entry.get("id", "?")), kind="knowledge")
        if scan["findings"]:
            errors.append(
                "$: entry contains instruction-like text that must be reviewed: "
                + ", ".join(f["id"] for f in scan["findings"][:4])
            )
        return errors

    def validate_all(self) -> list[str]:
        problems: list[str] = []
        seen: dict[str, str] = {}
        for path in self._entry_paths():
            rel = str(path.relative_to(self.root))
            try:
                entry = self._read_entry(path)
            except (KnowledgeError, ValueError, json.JSONDecodeError) as exc:
                problems.append(f"{rel}: unreadable entry: {exc}")
                continue
            for error in self.validate_entry(entry):
                problems.append(f"{rel}: {error}")
            entry_id = entry.get("id")
            if entry_id in seen:
                problems.append(f"{rel}: duplicate id {entry_id!r} (also in {seen[entry_id]})")
            elif isinstance(entry_id, str):
                seen[entry_id] = rel
            expected_category = path.parent.name
            if entry.get("category") != expected_category:
                problems.append(
                    f"{rel}: category {entry.get('category')!r} does not match folder {expected_category!r}"
                )
        return problems

    # -- duplicate detection --------------------------------------------
    def find_duplicates(self, entry: dict[str, Any], threshold: float = 0.82) -> list[dict[str, Any]]:
        target_tokens = _tokens(entry.get("statement", ""))
        target_hash = entry_checksum({**entry, "created": None, "updated": None, "checksum": None})
        matches: list[dict[str, Any]] = []
        for existing_id, existing in self.load_all().items():
            if existing_id == entry.get("id"):
                continue
            similarity = _jaccard(target_tokens, _tokens(existing.get("statement", "")))
            existing_hash = entry_checksum(existing)
            exact = similarity > 0.98 and target_hash == existing_hash
            if similarity >= threshold:
                matches.append(
                    {
                        "id": existing_id,
                        "similarity": round(similarity, 3),
                        "exact": exact,
                        "title": existing.get("title"),
                    }
                )
        return sorted(matches, key=lambda m: m["similarity"], reverse=True)

    # -- writing ---------------------------------------------------------
    def add(
        self,
        entry: dict[str, Any],
        *,
        overwrite: bool = False,
        allow_duplicate: bool = False,
    ) -> dict[str, Any]:
        entry = dict(entry)
        entry.setdefault("scope", "universal")
        entry.setdefault("status", "active")
        entry.setdefault("project", None)
        entry.setdefault("created", now_iso())
        entry.setdefault("updated", entry["created"])
        if not entry.get("id"):
            entry["id"] = slugify(entry.get("title", "entry"))
        entry["id"] = slugify(entry["id"])
        errors = self.validate_entry(entry)
        if errors:
            raise KnowledgeError("invalid knowledge entry:\n- " + "\n- ".join(errors))
        if not allow_duplicate:
            duplicates = self.find_duplicates(entry)
            if duplicates:
                top = duplicates[0]
                raise KnowledgeError(
                    f"possible duplicate of {top['id']!r} (similarity {top['similarity']}); "
                    "use --allow-duplicate if it is genuinely distinct"
                )
        target = self.root / entry["category"] / f"{entry['id']}.json"
        if target.exists() and not overwrite:
            raise KnowledgeError(f"entry already exists: {entry['id']} (use overwrite)")
        entry["checksum"] = entry_checksum(entry)
        dump_data(target, entry, "json")
        return entry

    def update(self, entry_id: str, changes: dict[str, Any]) -> dict[str, Any]:
        entry = self.get(entry_id)
        if entry is None:
            raise KnowledgeError(f"unknown entry: {entry_id}")
        if "id" in changes and changes["id"] != entry_id:
            raise KnowledgeError("entry ids are immutable; create a new entry instead")
        updated = {**entry, **changes, "id": entry_id, "updated": now_iso()}
        errors = self.validate_entry(updated)
        if errors:
            raise KnowledgeError("invalid update:\n- " + "\n- ".join(errors))
        updated["checksum"] = entry_checksum(updated)
        path = self.root / updated["category"] / f"{entry_id}.json"
        old_path = self.root / entry["category"] / f"{entry_id}.json"
        dump_data(path, updated, "json")
        if old_path != path and old_path.exists():
            old_path.unlink()
        return updated

    def remove(self, entry_id: str, hard: bool = False) -> dict[str, Any]:
        entry = self.get(entry_id)
        if entry is None:
            raise KnowledgeError(f"unknown entry: {entry_id}")
        path = self.root / entry["category"] / f"{entry_id}.json"
        if hard:
            path.unlink()
            return {"removed": entry_id, "mode": "hard"}
        entry["status"] = "deprecated"
        entry["updated"] = now_iso()
        entry["checksum"] = entry_checksum(entry)
        dump_data(path, entry, "json")
        return {"removed": entry_id, "mode": "deprecated"}

    # -- retrieval -------------------------------------------------------
    def search(
        self,
        query: str = "",
        *,
        category: str | None = None,
        tags: Iterable[str] | None = None,
        platform: str | None = None,
        include_deprecated: bool = False,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        query_tokens = _tokens(query)
        wanted_tags = {str(t).lower() for t in (tags or [])}
        results: list[dict[str, Any]] = []
        for entry_id, entry in self.load_all(include_deprecated=include_deprecated).items():
            if category and entry.get("category") != category:
                continue
            if entry.get("status") != "active" and not include_deprecated:
                continue
            entry_tags = {str(t).lower() for t in entry.get("tags", [])}
            if wanted_tags and not wanted_tags.issubset(entry_tags):
                continue
            applies = entry.get("applies_to") or {}
            platforms = [p.lower() for p in applies.get("platforms", [])]
            if platform and platforms and platform.lower() not in platforms:
                continue
            if platform and not platforms:
                pass  # no platform restriction: universal entry
            score = 0.0
            reasons: list[str] = []
            if query_tokens:
                fields = [
                    (entry_id.replace("-", " "), 4.0, "id"),
                    (entry.get("title", ""), 5.0, "title"),
                    (" ".join(entry_tags), 4.0, "tags"),
                    (entry.get("category", ""), 2.0, "category"),
                    (entry.get("statement", ""), 3.0, "statement"),
                    (" ".join(entry.get("guidance") or []), 1.5, "guidance"),
                    (" ".join(entry.get("anti_patterns") or []), 1.0, "anti-patterns"),
                    (" ".join(applies.get("product_types") or []), 2.0, "product-type"),
                ]
                for text, weight, label in fields:
                    haystack = text.lower()
                    hits = sum(1 for token in query_tokens if token in haystack)
                    if hits:
                        score += weight * hits
                        reasons.append(f"{label}:{hits}")
                if score == 0:
                    continue
                score += 3.0 if wanted_tags and wanted_tags.issubset(entry_tags) else 0.0
            else:
                score = 1.0
            confidence_bonus = {"high": 0.6, "medium": 0.3, "low": 0.0}.get(
                entry.get("confidence", "low"), 0.0
            )
            results.append(
                {
                    "id": entry_id,
                    "title": entry.get("title"),
                    "category": entry.get("category"),
                    "tags": sorted(entry_tags),
                    "confidence": entry.get("confidence"),
                    "statement": entry.get("statement"),
                    "score": round(score + confidence_bonus, 3),
                    "matched": reasons,
                    "scope": entry.get("scope"),
                    "project": entry.get("project"),
                    "path": entry.get("_path"),
                }
            )
        results.sort(key=lambda r: (-r["score"], r["id"]))
        return results[:limit]

    # -- index -----------------------------------------------------------
    def rebuild_index(self) -> dict[str, Any]:
        entries = self.load_all(include_deprecated=True)
        by_category: dict[str, int] = {}
        tag_counts: dict[str, int] = {}
        records = []
        for entry_id, entry in sorted(entries.items()):
            category = entry.get("category", "unknown")
            by_category[category] = by_category.get(category, 0) + 1
            for tag in entry.get("tags", []):
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
            records.append(
                {
                    "id": entry_id,
                    "title": entry.get("title"),
                    "category": category,
                    "tags": entry.get("tags", []),
                    "confidence": entry.get("confidence"),
                    "status": entry.get("status"),
                    "scope": entry.get("scope"),
                    "project": entry.get("project"),
                    "checksum": entry_checksum(entry),
                    "path": entry.get("_path"),
                }
            )
        index = {
            "schema_version": SCHEMA_VERSION,
            "generated": now_iso(),
            "counts": {
                "total": len(entries),
                "active": sum(1 for e in entries.values() if e.get("status") == "active"),
                "deprecated": sum(1 for e in entries.values() if e.get("status") != "active"),
                "by_category": dict(sorted(by_category.items())),
            },
            "tags": dict(sorted(tag_counts.items())),
            "entries": records,
        }
        dump_data(self.index_path, index, "json")
        return index

    def stats(self) -> dict[str, Any]:
        entries = self.load_all(include_deprecated=True)
        by_category: dict[str, int] = {}
        for entry in entries.values():
            by_category[entry.get("category", "unknown")] = (
                by_category.get(entry.get("category", "unknown"), 0) + 1
            )
        return {
            "root": str(self.root),
            "total": len(entries),
            "active": sum(1 for e in entries.values() if e.get("status") == "active"),
            "by_category": dict(sorted(by_category.items())),
            "projects": sorted({e["project"] for e in entries.values() if e.get("project")}),
        }

    # -- bundles ---------------------------------------------------------
    def export_bundle(self, path: Path | str, *, categories: Iterable[str] | None = None) -> Path:
        wanted = set(categories or CATEGORIES)
        entries = [
            {k: v for k, v in entry.items() if k != "_path"}
            for entry in self.load_all(include_deprecated=False).values()
            if entry.get("category") in wanted and entry.get("scope", "universal") == "universal"
        ]
        bundle = {
            "schema_version": SCHEMA_VERSION,
            "kind": "asdi-knowledge-bundle",
            "exported": now_iso(),
            "count": len(entries),
            "entries": entries,
        }
        return dump_data(Path(path), bundle, "json")

    def import_bundle(
        self,
        path: Path | str,
        *,
        authorize_reuse: bool = False,
        project: str | None = None,
    ) -> dict[str, Any]:
        data = load_data(Path(path))
        if isinstance(data, dict):
            raw_entries = data.get("entries", [])
        elif isinstance(data, list):
            raw_entries = data
        else:
            raise KnowledgeError("bundle must be a list or an object with an 'entries' list")
        added, skipped = [], []
        for raw in raw_entries:
            if not isinstance(raw, dict):
                skipped.append({"reason": "not an object"})
                continue
            entry = {k: v for k, v in raw.items() if k != "_path"}
            if entry.get("scope") == "project" and not authorize_reuse:
                skipped.append(
                    {
                        "id": entry.get("id"),
                        "reason": "project-scoped entry requires explicit authorization (--authorize-reuse)",
                    }
                )
                continue
            if entry.get("scope") == "project":
                if project:
                    entry["project"] = slugify(project)
                elif not entry.get("project"):
                    skipped.append({"id": entry.get("id"), "reason": "no project for scoped entry"})
                    continue
            try:
                added.append(self.add(entry, allow_duplicate=True)["id"])
            except KnowledgeError as exc:
                skipped.append({"id": entry.get("id"), "reason": str(exc)})
        return {"added": added, "skipped": skipped, "total": len(raw_entries)}

    def seed(self, entries: Iterable[dict[str, Any]]) -> dict[str, Any]:
        """Add bundled seed entries, skipping ones that already exist."""
        added, existing, failed = [], [], []
        for entry in entries:
            try:
                self.add(entry, allow_duplicate=True)
                added.append(entry["id"])
            except KnowledgeError as exc:
                message = str(exc)
                if "already exists" in message:
                    existing.append(entry["id"])
                else:
                    failed.append({"id": entry.get("id"), "reason": message})
        return {"added": added, "existing": existing, "failed": failed}
