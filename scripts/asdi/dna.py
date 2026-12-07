"""Design DNA: structured, evidence-labelled reference profiles.

The engine does not perform vision or browsing. It structures observations that
the host agent actually made (from an image it can see, source code it can read,
or a description the user gave) and enforces the rule that unobserved fields
stay ``unknown``. Merge, comparison, conflict detection, adaptation and export
are deterministic and testable.
"""

from __future__ import annotations

import copy
import json
from typing import Any, Iterable

from .schema import validate as schema_validate
from .util import content_hash, dumps_yaml, now_iso

UNKNOWN = "unknown"
_EMPTY = ("", None, [], {}, UNKNOWN)


class DnaError(ValueError):
    """Raised for invalid profiles or impossible operations."""


# --------------------------------------------------------------------------
# Construction
# --------------------------------------------------------------------------

def blank_profile(
    name: str,
    source_refs: Iterable[dict[str, Any]] | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ctx = {
        "product_type": UNKNOWN,
        "platform": UNKNOWN,
        "audience": UNKNOWN,
        "primary_task": UNKNOWN,
        "industry": UNKNOWN,
    }
    if context:
        ctx.update({k: v for k, v in context.items() if v is not None})
    return {
        "profile": {
            "name": name,
            "source_refs": [dict(ref) for ref in (source_refs or [])],
            "confidence": "low",
            "evidence_notes": [],
            "created": now_iso(),
            "updated": now_iso(),
        },
        "context": ctx,
        "identity": {"mood": [], "personality": [], "positioning": UNKNOWN},
        "typography": {
            "heading_role": UNKNOWN,
            "body_role": UNKNOWN,
            "hierarchy": UNKNOWN,
            "density": UNKNOWN,
            "exact_fonts": [],
            "scale_notes": UNKNOWN,
            "evidence": [],
        },
        "color": {
            "background_roles": [],
            "surface_roles": [],
            "text_roles": [],
            "accent_roles": [],
            "estimated_values": [],
            "contrast_notes": [],
        },
        "layout": {
            "composition": UNKNOWN,
            "grid": UNKNOWN,
            "density": UNKNOWN,
            "whitespace": UNKNOWN,
            "alignment": UNKNOWN,
            "sections": [],
        },
        "imagery": {
            "art_direction": UNKNOWN,
            "crop": UNKNOWN,
            "texture": UNKNOWN,
            "iconography": UNKNOWN,
            "subject_matter": [],
        },
        "components": {
            "navigation": UNKNOWN,
            "actions": UNKNOWN,
            "forms": UNKNOWN,
            "data_display": UNKNOWN,
            "feedback": UNKNOWN,
            "observed": [],
        },
        "interaction": {"observed_patterns": [], "inferred_patterns": [], "motion": UNKNOWN},
        "responsive": {"evidence": UNKNOWN, "observations": []},
        "accessibility": {"observations": [], "risks": [], "checked": []},
        "principles_to_adapt": [],
        "elements_to_avoid": [],
        "uncertainties": [],
        "observations": [],
    }


def _schema() -> dict[str, Any]:
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "knowledge" / "schema" / "design-dna.schema.json"
    return json.loads(path.read_text(encoding="utf-8"))


def validate(profile: dict[str, Any]) -> list[str]:
    errors = schema_validate(profile, _schema())
    refs = (profile.get("profile") or {}).get("source_refs") or []
    ids = [r.get("id") for r in refs if isinstance(r, dict)]
    if len(ids) != len(set(ids)):
        errors.append("$.profile.source_refs: source ids must be unique")
    confidence = (profile.get("profile") or {}).get("confidence")
    notes = (profile.get("profile") or {}).get("evidence_notes") or []
    if confidence == "high" and not notes and len(refs) < 2:
        errors.append(
            "$.profile.confidence: 'high' requires evidence notes or at least two references"
        )
    typography = profile.get("typography") or {}
    if typography.get("exact_fonts") and not typography.get("evidence"):
        errors.append(
            "$.typography.exact_fonts: exact font names require typography.evidence"
        )
    for index, item in enumerate(profile.get("color", {}).get("estimated_values", []) or []):
        value = item.get("value", "")
        if not item.get("role"):
            errors.append(f"$.color.estimated_values[{index}]: missing role")
        if not isinstance(value, str) or not value.strip():
            errors.append(f"$.color.estimated_values[{index}]: missing value")
    for index, obs in enumerate(profile.get("observations", []) or []):
        path = obs.get("path", "")
        if path and not _path_exists(profile, path):
            errors.append(
                f"$.observations[{index}].path: {path!r} is not a field in the Design DNA schema"
            )
    return errors


def _path_exists(profile: dict[str, Any], path: str) -> bool:
    node: Any = profile
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def get_path(profile: dict[str, Any], path: str, default: Any = None) -> Any:
    node: Any = profile
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def set_path(profile: dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    node: Any = profile
    for part in parts[:-1]:
        if not isinstance(node, dict):
            raise DnaError(f"cannot set {path}: {part} is not a mapping")
        node = node.setdefault(part, {})
    if not isinstance(node, dict):
        raise DnaError(f"cannot set {path}")
    node[parts[-1]] = value


# --------------------------------------------------------------------------
# Observation-driven extraction
# --------------------------------------------------------------------------

_CONFIDENCE_BY_EVIDENCE = {"observed": "high", "stated": "medium", "inferred": "low"}


def from_observations(
    name: str,
    observations: Iterable[dict[str, Any]],
    sources: Iterable[dict[str, Any]] | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a profile strictly from supplied observations.

    Each observation is ``{path, value, evidence_type, source_id, note?}`` where
    evidence_type is one of observed / stated / inferred. Fields that were not
    observed remain ``unknown``. Nothing is invented.
    """
    profile = blank_profile(name, sources, context)
    source_ids = {ref.get("id") for ref in profile["profile"]["source_refs"]}
    for index, obs in enumerate(observations):
        if not isinstance(obs, dict):
            raise DnaError(f"observation {index} is not an object")
        path = obs.get("path")
        if not isinstance(path, str) or not path:
            raise DnaError(f"observation {index} has no path")
        if "value" not in obs:
            raise DnaError(f"observation {index} has no value")
        evidence_type = obs.get("evidence_type", "inferred")
        if evidence_type not in _CONFIDENCE_BY_EVIDENCE:
            raise DnaError(
                f"observation {index} has invalid evidence_type {evidence_type!r}"
            )
        source_id = obs.get("source_id")
        if source_id and source_ids and source_id not in source_ids:
            raise DnaError(
                f"observation {index} references unknown source {source_id!r}"
            )
        if not _path_exists(profile, path):
            raise DnaError(f"observation {index}: {path!r} is not a Design DNA field")
        set_path(profile, path, copy.deepcopy(obs["value"]))
        profile["observations"].append(
            {
                "path": path,
                "value": obs["value"],
                "evidence_type": evidence_type,
                "source_id": source_id or (sorted(source_ids)[0] if source_ids else "user"),
                **({"confidence": obs["confidence"]} if obs.get("confidence") else {}),
                **({"note": obs["note"]} if obs.get("note") else {}),
            }
        )
    profile["profile"]["confidence"] = assess_confidence(profile)["level"]
    if profile["profile"]["confidence"] == "high" and not profile["profile"]["evidence_notes"]:
        profile["profile"]["evidence_notes"].append(
            "High confidence derived from multiple observed fields; see observations."
        )
    return profile


def assess_confidence(profile: dict[str, Any]) -> dict[str, Any]:
    """Compute a transparent coverage-based confidence, separate from the declared one."""
    leaves_total = 0
    leaves_known = 0
    unknown_paths: list[str] = []

    def walk(node: Any, path: str) -> None:
        nonlocal leaves_total, leaves_known
        if isinstance(node, dict):
            for key, value in node.items():
                if key in ("profile", "observations"):
                    continue
                walk(value, f"{path}.{key}" if path else key)
        elif isinstance(node, list):
            leaves_total += 1
            if node:
                leaves_known += 1
            else:
                unknown_paths.append(path)
        else:
            leaves_total += 1
            if node not in _EMPTY:
                leaves_known += 1
            else:
                unknown_paths.append(path)

    walk({k: v for k, v in profile.items() if k not in ("profile", "observations")}, "")
    coverage = leaves_known / leaves_total if leaves_total else 0.0
    observations = profile.get("observations") or []
    observed = sum(1 for o in observations if o.get("evidence_type") in ("observed", "stated"))
    evidence_ratio = observed / len(observations) if observations else 0.0
    sources = len((profile.get("profile") or {}).get("source_refs") or [])
    score = 0.65 * coverage + 0.35 * evidence_ratio
    if sources == 0:
        score = min(score, 0.4)
    level = "high" if score >= 0.72 and sources >= 2 else "medium" if score >= 0.42 else "low"
    return {
        "level": level,
        "score": round(score, 3),
        "coverage": round(coverage, 3),
        "evidence_ratio": round(evidence_ratio, 3),
        "sources": sources,
        "unknown_fields": unknown_paths[:40],
        "note": "Computed from evidence coverage, not a probability that the design is 'good'.",
    }


# --------------------------------------------------------------------------
# Comparison and merge
# --------------------------------------------------------------------------

def compare(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    """Return a structural diff between two profiles."""
    changes: list[dict[str, Any]] = []

    def walk(a: Any, b: Any, path: str) -> None:
        if isinstance(a, dict) and isinstance(b, dict):
            for key in sorted(set(a) | set(b)):
                walk(a.get(key), b.get(key), f"{path}.{key}" if path else key)
            return
        if a == b:
            return
        if a in _EMPTY and b not in _EMPTY:
            status = "right-only"
        elif b in _EMPTY and a not in _EMPTY:
            status = "left-only"
        else:
            status = "different"
        changes.append({"path": path, "left": a, "right": b, "status": status})

    walk(left, right, "")
    return {
        "identical": not changes,
        "count": len(changes),
        "changes": changes,
    }


def _union_lists(a: list[Any], b: list[Any]) -> list[Any]:
    out = list(a)
    seen = {content_hash(item) for item in out}
    for item in b:
        digest = content_hash(item)
        if digest not in seen:
            out.append(copy.deepcopy(item))
            seen.add(digest)
    return out


def merge(
    profiles: list[dict[str, Any]],
    strategy: str = "primary",
    name: str | None = None,
) -> dict[str, Any]:
    """Merge profiles with explicit conflict reporting.

    strategy:
      - primary   keep the first profile's value, record the conflict
      - consensus keep a value only when every profile agrees, else unknown
      - strict    like primary, but mark the result blocked when conflicts exist
    """
    if not profiles:
        raise DnaError("merge requires at least one profile")
    if strategy not in ("primary", "consensus", "strict"):
        raise DnaError(f"unknown merge strategy: {strategy}")
    for index, profile in enumerate(profiles):
        errors = validate(profile)
        if errors:
            raise DnaError(f"profile {index} is invalid:\n- " + "\n- ".join(errors))

    result = copy.deepcopy(profiles[0])
    result["profile"]["name"] = (name or " + ".join(
        p["profile"]["name"] for p in profiles if p.get("profile", {}).get("name")
    ))[:120]
    result["profile"]["created"] = now_iso()
    result["profile"]["updated"] = now_iso()
    result["profile"]["confidence"] = min(
        (p["profile"].get("confidence", "low") for p in profiles),
        key=lambda c: {"low": 0, "medium": 1, "high": 2}.get(c, 0),
    )
    conflicts: list[dict[str, Any]] = []

    def combine(values: list[Any], path: str) -> Any:
        present = [v for v in values if v not in _EMPTY]
        if not present:
            return copy.deepcopy(values[0]) if values else UNKNOWN
        if all(v == present[0] for v in present):
            return copy.deepcopy(present[0])
        if all(isinstance(v, list) for v in present):
            merged: list[Any] = []
            for value in present:
                merged = _union_lists(merged, value)
            return merged
        conflicts.append({"path": path, "values": present})
        if strategy == "consensus":
            return [] if isinstance(present[0], list) else UNKNOWN
        return copy.deepcopy(present[0])

    def walk(nodes: list[Any], path: str) -> Any:
        first = nodes[0]
        if isinstance(first, dict):
            keys: list[str] = []
            for node in nodes:
                for key in node:
                    if key not in keys:
                        keys.append(key)
            return {key: walk([n.get(key) for n in nodes], f"{path}.{key}" if path else key) for key in keys}
        if isinstance(first, list):
            return combine([n for n in nodes], path)
        return combine(nodes, path)

    for section in result:
        if section in ("profile", "observations"):
            continue
        result[section] = walk([p.get(section) for p in profiles], section)

    # union provenance and observations
    source_refs: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for profile in profiles:
        for ref in profile.get("profile", {}).get("source_refs", []):
            ref_id = ref.get("id")
            if ref_id in seen_ids:
                continue
            seen_ids.add(ref_id)
            source_refs.append(copy.deepcopy(ref))
    result["profile"]["source_refs"] = source_refs
    result["profile"]["evidence_notes"] = _union_lists(
        [n for p in profiles for n in p.get("profile", {}).get("evidence_notes", [])], []
    )
    result["observations"] = _union_lists(
        [n for p in profiles for n in p.get("observations", [])], []
    )
    result["uncertainties"] = _union_lists(
        [n for p in profiles for n in p.get("uncertainties", [])], []
    )
    if conflicts:
        result["uncertainties"] = _union_lists(
            result["uncertainties"],
            [f"References disagree on {c['path']}; resolve explicitly before implementation." for c in conflicts],
        )
    return {
        "profile": result,
        "conflicts": conflicts,
        "strategy": strategy,
        "blocked": strategy == "strict" and bool(conflicts),
        "sources": len(source_refs),
    }


# --------------------------------------------------------------------------
# Adaptation
# --------------------------------------------------------------------------

def adapt(profile: dict[str, Any], constraints: dict[str, Any]) -> dict[str, Any]:
    """Adapt a profile to target constraints, recording every change.

    Supported constraints: platform, product_type, audience, primary_task,
    accessibility ("strict"|"standard"), max_motion ("none"|"reduced"|"full"),
    brand_colors ({"accent": "...", "background": "..."}), keep_identity (bool).
    """
    errors = validate(profile)
    if errors:
        raise DnaError("cannot adapt an invalid profile:\n- " + "\n- ".join(errors))
    result = copy.deepcopy(profile)
    changes: list[dict[str, Any]] = []
    warnings: list[str] = []

    def change(path: str, value: Any, reason: str) -> None:
        before = get_path(result, path)
        if before == value:
            return
        set_path(result, path, value)
        changes.append({"path": path, "from": before, "to": value, "reason": reason})

    for field in ("platform", "product_type", "audience", "primary_task"):
        if constraints.get(field):
            change(f"context.{field}", constraints[field], "target project constraint")

    source_platform = get_path(profile, "context.platform", UNKNOWN)
    target_platform = constraints.get("platform")
    if target_platform and source_platform not in (UNKNOWN, target_platform):
        warnings.append(
            f"Reference platform ({source_platform}) differs from target ({target_platform}); "
            "do not transplant layout conventions without re-checking navigation, input, and density."
        )

    if constraints.get("accessibility") == "strict":
        checked = list(result.get("accessibility", {}).get("checked") or [])
        for requirement in (
            "contrast verified for text and essential controls",
            "keyboard and focus order verified",
            "accessible names verified",
            "reduced-motion behaviour verified",
        ):
            if requirement not in checked:
                checked.append(requirement)
        result.setdefault("accessibility", {})["checked"] = checked
        changes.append(
            {
                "path": "accessibility.checked",
                "from": "previous list",
                "to": checked,
                "reason": "strict accessibility constraint adds required verification items",
            }
        )
        if not (result.get("color", {}).get("contrast_notes") or []):
            warnings.append(
                "Strict accessibility requested but the profile has no contrast evidence; "
                "contrast must be verified on the implementation, not assumed from references."
            )

    motion = constraints.get("max_motion")
    if motion in ("none", "reduced"):
        change(
            "interaction.motion",
            "minimal, purposeful; respect reduced-motion"
            if motion == "reduced"
            else "no decorative motion; essential transitions only",
            f"max_motion={motion} constraint",
        )

    brand_colors = constraints.get("brand_colors") or {}
    if isinstance(brand_colors, dict):
        estimates = list(result.get("color", {}).get("estimated_values") or [])
        role_map = {
            "accent": "accent_roles",
            "background": "background_roles",
            "surface": "surface_roles",
            "text": "text_roles",
        }
        for role, value in brand_colors.items():
            if role not in role_map:
                warnings.append(f"unknown brand colour role ignored: {role}")
                continue
            list_path = f"color.{role_map[role]}"
            current = list(get_path(result, list_path) or [])
            if value not in current:
                current.append(value)
                change(list_path, current, "user-supplied brand colour (stated evidence)")
                estimates.append(
                    {
                        "role": role,
                        "value": value,
                        "confidence": "high",
                        "evidence": "user-supplied brand token",
                    }
                )
        change("color.estimated_values", estimates, "brand colours recorded as stated evidence")

    if constraints.get("keep_identity") is False:
        warnings.append(
            "keep_identity=false: the target may diverge from the reference identity; "
            "document the new direction rather than copying the source."
        )

    result["profile"]["updated"] = now_iso()
    return {"profile": result, "changes": changes, "warnings": warnings}


# --------------------------------------------------------------------------
# Export
# --------------------------------------------------------------------------

def to_json(profile: dict[str, Any]) -> str:
    return json.dumps(profile, indent=2, ensure_ascii=False) + "\n"


def to_yaml(profile: dict[str, Any]) -> str:
    return dumps_yaml(profile) + "\n"


def summarize(profile: dict[str, Any]) -> dict[str, Any]:
    """Compact view for a design brief, including honest unknowns."""
    confidence = assess_confidence(profile)
    return {
        "name": get_path(profile, "profile.name"),
        "declared_confidence": get_path(profile, "profile.confidence"),
        "assessed_confidence": confidence["level"],
        "sources": [
            {k: ref.get(k) for k in ("id", "kind", "title", "url") if ref.get(k)}
            for ref in get_path(profile, "profile.source_refs", [])
        ],
        "platform": get_path(profile, "context.platform"),
        "mood": get_path(profile, "identity.mood", []),
        "typography": {
            "heading_role": get_path(profile, "typography.heading_role"),
            "body_role": get_path(profile, "typography.body_role"),
            "density": get_path(profile, "typography.density"),
        },
        "color_roles": {
            "background": get_path(profile, "color.background_roles", []),
            "text": get_path(profile, "color.text_roles", []),
            "accent": get_path(profile, "color.accent_roles", []),
        },
        "layout": {
            "composition": get_path(profile, "layout.composition"),
            "grid": get_path(profile, "layout.grid"),
            "density": get_path(profile, "layout.density"),
        },
        "principles_to_adapt": get_path(profile, "principles_to_adapt", []),
        "elements_to_avoid": get_path(profile, "elements_to_avoid", []),
        "unknowns": confidence["unknown_fields"],
    }
