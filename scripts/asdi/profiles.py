"""Project-scoped design memory.

Profiles live in separate directories and are never merged across projects by
default. Import/export preserves provenance, and secret-like values are
rejected instead of stored.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from . import SCHEMA_VERSION
from .schema import validate as schema_validate
from .security import contains_secret, scan_text
from .util import dump_data, load_data, now_iso, safe_join, slugify

_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "knowledge" / "schema" / "project-profile.schema.json"
_FORBIDDEN_KEYS = {
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "token",
    "access_token",
    "refresh_token",
    "private_key",
    "credentials",
}


class ProfileError(ValueError):
    """Raised for invalid profile operations."""


def _schema() -> dict[str, Any]:
    return json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))


def _reject_secrets(value: Any, path: str = "") -> list[str]:
    problems: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            key_text = str(key)
            if key_text.lower() in _FORBIDDEN_KEYS:
                problems.append(f"{path}.{key_text}: credentials and tokens must not be stored")
            problems.extend(_reject_secrets(item, f"{path}.{key_text}" if path else key_text))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            problems.extend(_reject_secrets(item, f"{path}[{index}]"))
    elif isinstance(value, str) and contains_secret(value):
        problems.append(f"{path}: value looks like a credential; remove it")
    return problems


def validate(profile: dict[str, Any]) -> list[str]:
    errors = schema_validate(profile, _schema())
    errors.extend(_reject_secrets(profile))
    project = profile.get("project") or {}
    if project.get("id") and project.get("id") != slugify(project["id"]):
        errors.append("$.project.id must be a lowercase slug")
    for index, decision in enumerate(profile.get("decisions", []) or []):
        if not decision.get("rationale"):
            errors.append(f"$.decisions[{index}]: decisions require a rationale")
    return errors


def blank_profile(
    project_id: str,
    name: str,
    *,
    description: str = "",
    product_type: str = "unknown",
    platforms: Iterable[str] | None = None,
    audience: str = "",
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "project": {
            "id": slugify(project_id),
            "name": name,
            "description": description,
            "product_type": product_type,
            "platforms": list(platforms or []),
            "audience": audience,
            "brand_personality": [],
        },
        "constraints": {"accessibility": "unspecified", "technical": [], "brand_rules": []},
        "dna": None,
        "references": {"approved": [], "rejected": []},
        "tokens": {},
        "decisions": [],
        "open_questions": [],
        "privacy": {"contains_private_material": False, "sharing_allowed": False},
        "created": now_iso(),
        "updated": now_iso(),
    }


class ProfileStore:
    def __init__(self, root: Path | str):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, project_id: str) -> Path:
        return safe_join(self.root, f"{slugify(project_id)}.json")

    def create(self, profile: dict[str, Any], *, overwrite: bool = False) -> Path:
        errors = validate(profile)
        if errors:
            raise ProfileError("invalid profile:\n- " + "\n- ".join(errors))
        target = self.path_for(profile["project"]["id"])
        if target.exists() and not overwrite:
            raise ProfileError(f"profile already exists: {target.name} (use overwrite)")
        dump_data(target, profile, "json")
        return target

    def load(self, project_id: str) -> dict[str, Any]:
        target = self.path_for(project_id)
        if not target.is_file():
            raise ProfileError(f"unknown profile: {project_id}")
        profile = load_data(target)
        errors = validate(profile)
        if errors:
            raise ProfileError("stored profile is invalid:\n- " + "\n- ".join(errors))
        return profile

    def save(self, profile: dict[str, Any]) -> Path:
        profile["updated"] = now_iso()
        errors = validate(profile)
        if errors:
            raise ProfileError("invalid profile:\n- " + "\n- ".join(errors))
        target = self.path_for(profile["project"]["id"])
        dump_data(target, profile, "json")
        return target

    def update(self, project_id: str, changes: dict[str, Any]) -> dict[str, Any]:
        profile = self.load(project_id)
        for key, value in changes.items():
            if key in ("project", "constraints", "references", "tokens", "privacy") and isinstance(value, dict):
                profile[key] = {**profile.get(key, {}), **value}
            else:
                profile[key] = value
        profile["updated"] = now_iso()
        self.save(profile)
        return profile

    def delete(self, project_id: str, *, confirm: bool = False) -> dict[str, Any]:
        if not confirm:
            raise ProfileError("deletion requires confirm=True; profiles are project memory")
        target = self.path_for(project_id)
        if not target.is_file():
            raise ProfileError(f"unknown profile: {project_id}")
        target.unlink()
        return {"deleted": project_id}

    def list(self) -> list[dict[str, Any]]:
        records = []
        for path in sorted(self.root.glob("*.json")):
            try:
                profile = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                records.append({"file": path.name, "error": "unreadable"})
                continue
            project = profile.get("project") or {}
            records.append(
                {
                    "id": project.get("id"),
                    "name": project.get("name"),
                    "platforms": project.get("platforms", []),
                    "decisions": len(profile.get("decisions", []) or []),
                    "updated": profile.get("updated"),
                    "file": path.name,
                }
            )
        return records

    def add_decision(
        self,
        project_id: str,
        decision: str,
        rationale: str,
        *,
        alternatives: Iterable[str] | None = None,
        supersedes: str | None = None,
    ) -> dict[str, Any]:
        if not decision.strip() or not rationale.strip():
            raise ProfileError("a decision needs both a statement and a rationale")
        profile = self.load(project_id)
        existing = {item["id"] for item in profile.get("decisions", [])}
        index = len(existing) + 1
        decision_id = f"D{index:03d}"
        while decision_id in existing:
            index += 1
            decision_id = f"D{index:03d}"
        entry = {
            "id": decision_id,
            "date": now_iso()[:10],
            "decision": decision,
            "rationale": rationale,
            "alternatives": list(alternatives or []),
            "status": "accepted",
        }
        if supersedes:
            entry["supersedes"] = supersedes
            for item in profile.get("decisions", []):
                if item.get("id") == supersedes:
                    item["status"] = "superseded"
        profile.setdefault("decisions", []).append(entry)
        self.save(profile)
        return entry

    def add_reference(
        self,
        project_id: str,
        *,
        approved: bool,
        reference_id: str,
        title: str,
        source: str = "",
        why: str = "",
        permission: str = "unknown",
        reason: str = "",
    ) -> dict[str, Any]:
        profile = self.load(project_id)
        refs = profile.setdefault("references", {"approved": [], "rejected": []})
        if approved:
            if any(item["id"] == reference_id for item in refs["approved"]):
                raise ProfileError(f"reference already approved: {reference_id}")
            refs["approved"].append(
                {
                    "id": reference_id,
                    "title": title,
                    "source": source,
                    "why": why,
                    "permission": permission,
                }
            )
        else:
            if not reason:
                raise ProfileError("rejected references need a reason")
            refs["rejected"].append({"id": reference_id, "title": title, "reason": reason})
        self.save(profile)
        return profile["references"]

    def attach_dna(
        self,
        project_id: str,
        *,
        summary: str,
        profile_path: str,
        confidence: str = "low",
    ) -> dict[str, Any]:
        if confidence not in ("low", "medium", "high"):
            raise ProfileError("confidence must be low, medium, or high")
        profile = self.load(project_id)
        profile["dna"] = {"summary": summary, "profile_path": profile_path, "confidence": confidence}
        self.save(profile)
        return profile["dna"]

    def export(self, project_id: str, destination: Path | str, fmt: str = "json") -> Path:
        profile = self.load(project_id)
        destination = Path(destination)
        if destination.is_dir():
            destination = destination / f"{project_id}.{fmt}"
        return dump_data(destination, profile, fmt)

    def import_profile(
        self,
        source: Path | str,
        *,
        new_project_id: str | None = None,
        overwrite: bool = False,
    ) -> dict[str, Any]:
        profile = load_data(Path(source))
        if not isinstance(profile, dict):
            raise ProfileError("imported profile must be an object")
        if new_project_id:
            profile.setdefault("project", {})["id"] = slugify(new_project_id)
        profile.setdefault("schema_version", SCHEMA_VERSION)
        profile.setdefault("created", now_iso())
        profile["updated"] = now_iso()
        errors = validate(profile)
        if errors:
            raise ProfileError("imported profile is invalid:\n- " + "\n- ".join(errors))
        self.create(profile, overwrite=overwrite)
        return profile

    def duplicate(self, project_id: str, new_project_id: str, new_name: str | None = None) -> dict[str, Any]:
        profile = self.load(project_id)
        profile = json.loads(json.dumps(profile))
        profile["project"]["id"] = slugify(new_project_id)
        if new_name:
            profile["project"]["name"] = new_name
        profile["created"] = now_iso()
        profile["updated"] = now_iso()
        self.create(profile)
        return profile


def scan_profile_for_sharing(profile: dict[str, Any]) -> dict[str, Any]:
    """Report what must be reviewed before a profile leaves the project."""
    text = json.dumps(profile, ensure_ascii=False)
    scan = scan_text(text, source="profile", kind="project-profile")
    return {
        "private_material": bool((profile.get("privacy") or {}).get("contains_private_material")),
        "sharing_allowed": bool((profile.get("privacy") or {}).get("sharing_allowed")),
        "findings": scan["findings"],
        "recommendation": (
            "Do not share: profile is marked private or contains flagged content."
            if (profile.get("privacy") or {}).get("contains_private_material") or scan["findings"]
            else "No static issues found; confirm references' licences before sharing."
        ),
    }
