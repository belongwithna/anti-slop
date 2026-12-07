"""Visual benchmark: weighted scoring, critical gates, regression, distinctness.

Scores are only accepted with evidence. Critical gate failures are reported
separately and can never be averaged away by a high weighted score. The engine
does not claim pixel-level comparison; it evaluates the evidence the host agent
actually gathered.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from .util import now_iso

DIMENSIONS: list[dict[str, Any]] = [
    {
        "id": "visual_identity",
        "label": "Visual identity and originality",
        "weight": 20,
        "description": "Distinctive, coherent direction that fits the product rather than a template.",
    },
    {
        "id": "visual_hierarchy",
        "label": "Visual hierarchy",
        "weight": 15,
        "description": "Clear prioritisation, scanability, and primary-action emphasis.",
    },
    {
        "id": "context_relevance",
        "label": "Context relevance",
        "weight": 15,
        "description": "Fits product, audience, content, task, and platform conventions.",
    },
    {
        "id": "layout_composition",
        "label": "Layout composition",
        "weight": 15,
        "description": "Effective grid, density, spacing, and responsive structure.",
    },
    {
        "id": "typography",
        "label": "Typography",
        "weight": 10,
        "description": "Readability, hierarchy, and appropriate type roles.",
    },
    {
        "id": "usability_accessibility",
        "label": "Usability and accessibility",
        "weight": 10,
        "description": "Understandable, operable, inclusive interaction.",
    },
    {
        "id": "consistency",
        "label": "Consistency",
        "weight": 10,
        "description": "Coherent tokens, components, states, and terminology.",
    },
    {
        "id": "interaction_quality",
        "label": "Interaction quality",
        "weight": 5,
        "description": "Useful feedback, state clarity, and purposeful motion.",
    },
]

CRITICAL_GATES: list[dict[str, str]] = [
    {"id": "primary_task", "label": "Primary task can be completed"},
    {"id": "readability", "label": "Essential text and controls are readable"},
    {"id": "keyboard_focus", "label": "Keyboard access and focus work for core flows"},
    {"id": "accessible_names", "label": "Important controls have accessible names"},
    {"id": "mobile_core", "label": "Mobile layout does not clip or block core functionality"},
    {"id": "contrast_state", "label": "Contrast and state communication do not create barriers"},
    {"id": "existing_functionality", "label": "Required existing functionality is preserved"},
    {"id": "no_fabricated_facts", "label": "No fabricated business facts presented as real"},
]

DIMENSION_IDS = {d["id"] for d in DIMENSIONS}
GATE_IDS = {g["id"] for g in CRITICAL_GATES}


class BenchmarkError(ValueError):
    """Raised for malformed evaluations."""


def blank_evaluation(name: str, workflow: str = "audit", platform: str = "web") -> dict[str, Any]:
    return {
        "schema_version": "2.0",
        "subject": {"name": name, "workflow": workflow, "platform": platform},
        "scores": {dimension["id"]: {"score": None, "evidence": []} for dimension in DIMENSIONS},
        "critical_gates": {gate["id"]: {"status": "not-verified", "evidence": ""} for gate in CRITICAL_GATES},
        "findings": [],
        "limitations": [],
        "evaluated_at": now_iso(),
    }


def _validate_evaluation(evaluation: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(evaluation, dict):
        return ["evaluation must be an object"]
    scores = evaluation.get("scores")
    if not isinstance(scores, dict):
        return ["evaluation.scores must be an object"]
    for dimension in DIMENSIONS:
        dim_id = dimension["id"]
        entry = scores.get(dim_id)
        if not isinstance(entry, dict):
            errors.append(f"missing score for {dim_id}")
            continue
        score = entry.get("score")
        if not isinstance(score, (int, float)) or isinstance(score, bool):
            errors.append(f"{dim_id}.score must be a number from 0 to 5")
        elif not 0 <= float(score) <= 5:
            errors.append(f"{dim_id}.score must be between 0 and 5")
        evidence = entry.get("evidence")
        if not evidence or not isinstance(evidence, list) or not any(str(e).strip() for e in evidence):
            errors.append(f"{dim_id} has no evidence; scores require evidence")
    extra = set(scores) - DIMENSION_IDS
    if extra:
        errors.append(f"unknown score dimensions: {sorted(extra)}")
    gates = evaluation.get("critical_gates") or {}
    for gate in CRITICAL_GATES:
        status = (gates.get(gate["id"]) or {}).get("status")
        if status not in ("pass", "fail", "not-verified"):
            errors.append(f"gate {gate['id']} must be pass, fail, or not-verified")
        elif status in ("pass", "fail") and not str((gates.get(gate["id"]) or {}).get("evidence", "")).strip():
            errors.append(f"gate {gate['id']} needs evidence for a {status} result")
    return errors


def _band(score: float) -> str:
    if score >= 90:
        return "strong"
    if score >= 80:
        return "good"
    if score >= 70:
        return "needs-work"
    return "revisit-direction"


def evaluate(evaluation: dict[str, Any]) -> dict[str, Any]:
    errors = _validate_evaluation(evaluation)
    if errors:
        raise BenchmarkError("invalid evaluation:\n- " + "\n- ".join(errors))
    scores = evaluation["scores"]
    dimensions = []
    weighted_total = 0.0
    for dimension in DIMENSIONS:
        entry = scores[dimension["id"]]
        raw = float(entry["score"])
        weighted = raw / 5.0 * dimension["weight"]
        weighted_total += weighted
        dimensions.append(
            {
                "id": dimension["id"],
                "label": dimension["label"],
                "weight": dimension["weight"],
                "score": raw,
                "weighted": round(weighted, 2),
                "evidence": entry.get("evidence", []),
            }
        )
    gates = []
    failures, unverified = [], []
    for gate in CRITICAL_GATES:
        entry = (evaluation.get("critical_gates") or {}).get(gate["id"]) or {}
        status = entry.get("status", "not-verified")
        gates.append(
            {
                "id": gate["id"],
                "label": gate["label"],
                "status": status,
                "evidence": entry.get("evidence", ""),
            }
        )
        if status == "fail":
            failures.append(gate["id"])
        elif status == "not-verified":
            unverified.append(gate["id"])
    if failures:
        status = "blocked"
    elif unverified:
        status = "unverified"
    else:
        status = "verified"
    result = {
        "schema_version": "2.0",
        "subject": evaluation.get("subject", {}),
        "evaluated_at": evaluation.get("evaluated_at", now_iso()),
        "dimensions": dimensions,
        "weighted_score": round(weighted_total, 1),
        "max_score": 100,
        "band": _band(round(weighted_total, 1)),
        "gates": gates,
        "critical_failures": failures,
        "unverified_gates": unverified,
        "status": status,
        "findings": evaluation.get("findings", []),
        "limitations": list(evaluation.get("limitations") or [])
        + [
            "Weighted score is a heuristic summary, not a certification.",
            "A blocked status cannot be overridden by the numeric score.",
        ],
        "notes": [],
    }
    if failures:
        result["notes"].append(
            "Critical failure(s) present: "
            + ", ".join(failures)
            + ". The numeric score is reported for diagnosis only."
        )
    if unverified:
        result["notes"].append(
            "Unverified gate(s): "
            + ", ".join(unverified)
            + ". Do not describe the design as validated."
        )
    return result


def compare(before: dict[str, Any], after: dict[str, Any], regression_threshold: float = 0.5) -> dict[str, Any]:
    """Compare two evaluated results (or raw evaluations) and detect regressions."""
    left = before if "weighted_score" in before else evaluate(before)
    right = after if "weighted_score" in after else evaluate(after)
    left_scores = {d["id"]: d["score"] for d in left["dimensions"]}
    right_scores = {d["id"]: d["score"] for d in right["dimensions"]}
    changes = []
    regressions = []
    for dimension in DIMENSIONS:
        dim_id = dimension["id"]
        delta = round(right_scores[dim_id] - left_scores[dim_id], 2)
        change = {
            "id": dim_id,
            "label": dimension["label"],
            "before": left_scores[dim_id],
            "after": right_scores[dim_id],
            "delta": delta,
        }
        changes.append(change)
        if delta <= -regression_threshold:
            regressions.append(change)
    delta_total = round(right["weighted_score"] - left["weighted_score"], 1)
    left_gates = {g["id"]: g["status"] for g in left["gates"]}
    right_gates = {g["id"]: g["status"] for g in right["gates"]}
    gate_changes = [
        {
            "id": gate_id,
            "before": left_gates.get(gate_id),
            "after": right_gates.get(gate_id),
        }
        for gate_id in sorted(set(left_gates) | set(right_gates))
        if left_gates.get(gate_id) != right_gates.get(gate_id)
    ]
    new_failures = sorted(set(right["critical_failures"]) - set(left["critical_failures"]))
    resolved_failures = sorted(set(left["critical_failures"]) - set(right["critical_failures"]))
    if regressions or new_failures:
        verdict = "regressed"
    elif delta_total > 0:
        verdict = "improved"
    elif delta_total < 0:
        verdict = "declined"
    else:
        verdict = "unchanged"
    return {
        "schema_version": "2.0",
        "before": {"name": left.get("subject", {}).get("name"), "score": left["weighted_score"], "status": left["status"]},
        "after": {"name": right.get("subject", {}).get("name"), "score": right["weighted_score"], "status": right["status"]},
        "delta": delta_total,
        "dimensions": changes,
        "regressions": regressions,
        "gate_changes": gate_changes,
        "new_critical_failures": new_failures,
        "resolved_critical_failures": resolved_failures,
        "verdict": verdict,
        "threshold": regression_threshold,
        "note": "Regressions are dimension drops at or beyond the threshold, plus new critical failures.",
    }


def to_markdown(result: dict[str, Any]) -> str:
    subject = result.get("subject", {})
    lines = [
        f"# Design benchmark — {subject.get('name', 'untitled')}",
        "",
        f"- Workflow: {subject.get('workflow', 'unknown')}",
        f"- Platform: {subject.get('platform', 'unknown')}",
        f"- Status: **{result.get('status', 'unknown')}**",
        f"- Weighted score: **{result.get('weighted_score', 'n/a')}/100** ({result.get('band', 'n/a')})",
        "",
        "| Dimension | Weight | Score (0–5) | Weighted | Evidence |",
        "|---|---:|---:|---:|---|",
    ]
    for dimension in result.get("dimensions", []):
        evidence = "; ".join(str(e) for e in dimension.get("evidence", []))
        evidence = evidence.replace("|", "\\|")[:180]
        lines.append(
            f"| {dimension['label']} | {dimension['weight']} | {dimension['score']} | "
            f"{dimension['weighted']} | {evidence} |"
        )
    lines.extend(["", "## Critical gates", "", "| Gate | Status | Evidence |", "|---|---|---|"])
    for gate in result.get("gates", []):
        lines.append(
            f"| {gate['label']} | {gate['status']} | {str(gate.get('evidence', '')).replace('|', chr(92) + '|')[:160]} |"
        )
    if result.get("notes"):
        lines.extend(["", "## Notes", ""] + [f"- {note}" for note in result["notes"]])
    if result.get("limitations"):
        lines.extend(["", "## Limitations", ""] + [f"- {note}" for note in result["limitations"]])
    return "\n".join(lines) + "\n"


def to_comparison_markdown(comparison: dict[str, Any]) -> str:
    lines = [
        "# Before / after comparison",
        "",
        f"- Before: {comparison['before']['score']} ({comparison['before']['status']})",
        f"- After: {comparison['after']['score']} ({comparison['after']['status']})",
        f"- Delta: {comparison['delta']:+}",
        f"- Verdict: **{comparison['verdict']}**",
        "",
        "| Dimension | Before | After | Delta |",
        "|---|---:|---:|---:|",
    ]
    for change in comparison["dimensions"]:
        lines.append(
            f"| {change['label']} | {change['before']} | {change['after']} | {change['delta']:+} |"
        )
    if comparison["regressions"]:
        lines.extend(["", "## Regressions", ""])
        lines.extend(
            f"- {item['label']} dropped {abs(item['delta'])} points" for item in comparison["regressions"]
        )
    if comparison["new_critical_failures"]:
        lines.extend(["", "## New critical failures", ""])
        lines.extend(f"- {gate}" for gate in comparison["new_critical_failures"])
    if comparison["resolved_critical_failures"]:
        lines.extend(["", "## Resolved critical failures", ""])
        lines.extend(f"- {gate}" for gate in comparison["resolved_critical_failures"])
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Scenario distinctness benchmark
# --------------------------------------------------------------------------

def _direction_tokens(direction: Any) -> set[str]:
    if isinstance(direction, str):
        text = direction
    else:
        text = json.dumps(direction, ensure_ascii=False)
    return {
        token
        for token in re.split(r"[^a-z0-9]+", text.lower())
        if len(token) > 3 and token not in {"unknown", "true", "false", "null", "design", "with"}
    }


def evaluate_distinctness(
    directions: list[dict[str, Any]], threshold: float = 0.8
) -> dict[str, Any]:
    """Detect whether generated directions are contextually distinct.

    Each item: {"scenario": str, "direction": object|str}. Similarity is token
    Jaccard over the direction content. High similarity across unrelated
    scenarios is evidence of template repetition.
    """
    if len(directions) < 2:
        raise BenchmarkError("distinctness requires at least two directions")
    tokens = []
    for index, item in enumerate(directions):
        if not isinstance(item, dict) or "direction" not in item:
            raise BenchmarkError(f"direction {index} must be an object with a 'direction' key")
        tokens.append(_direction_tokens(item["direction"]))
    pairs = []
    for i in range(len(directions)):
        for j in range(i + 1, len(directions)):
            a, b = tokens[i], tokens[j]
            similarity = len(a & b) / len(a | b) if (a | b) else 0.0
            pairs.append(
                {
                    "a": directions[i].get("scenario", f"#{i}"),
                    "b": directions[j].get("scenario", f"#{j}"),
                    "similarity": round(similarity, 3),
                    "flagged": similarity >= threshold,
                }
            )
    flagged = [p for p in pairs if p["flagged"]]
    average = sum(p["similarity"] for p in pairs) / len(pairs)
    verdict = "template-repetition" if flagged else "distinct"
    if not flagged and average > 0.6:
        verdict = "low-variation"
    return {
        "schema_version": "2.0",
        "scenarios": len(directions),
        "threshold": threshold,
        "pairs": pairs,
        "average_similarity": round(average, 3),
        "max_similarity": round(max(p["similarity"] for p in pairs), 3),
        "flagged_pairs": len(flagged),
        "verdict": verdict,
        "note": (
            "Token similarity is a coarse proxy. It detects repeated vocabulary and structure, "
            "not visual identity; pair it with human review."
        ),
    }


def load_scenarios(path: Path | str) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        scenarios = data.get("scenarios", [])
    else:
        scenarios = data
    if not isinstance(scenarios, list):
        raise BenchmarkError("scenario file must contain a list or {'scenarios': [...]}")
    return scenarios


def validate_scenarios(scenarios: Iterable[dict[str, Any]]) -> list[str]:
    errors = []
    ids = set()
    for index, scenario in enumerate(scenarios):
        if not isinstance(scenario, dict):
            errors.append(f"scenario {index} is not an object")
            continue
        for key in ("id", "name", "product_type", "platform", "brief", "must_consider", "traps"):
            if key not in scenario:
                errors.append(f"scenario {index} missing {key!r}")
        if scenario.get("id") in ids:
            errors.append(f"duplicate scenario id {scenario.get('id')!r}")
        ids.add(scenario.get("id"))
        if not scenario.get("must_consider"):
            errors.append(f"scenario {index} has no must_consider entries")
    return errors
