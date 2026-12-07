"""Optional design-research log.

This module never fetches anything. It plans queries, records sources that the
host agent actually inspected, scores source credibility, and audits the log for
unsupported claims. When no browser is available the log can still hold
user-supplied sources and is explicitly marked as offline research.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from . import SCHEMA_VERSION
from .references import normalize_url
from .util import dump_data, load_data, now_iso, slugify

SOURCE_TYPES = {
    "official-guideline": {
        "credibility": 5,
        "note": "Platform or standards documentation; authoritative for conventions and requirements.",
    },
    "primary-case-study": {
        "credibility": 4,
        "note": "The team's own project page or write-up; inspectable reasoning.",
    },
    "reputable-gallery": {
        "credibility": 3,
        "note": "Curated gallery; useful discovery, not evidence of usability.",
    },
    "practitioner-article": {
        "credibility": 2,
        "note": "Individual analysis; verify claims against primary sources.",
    },
    "community-discussion": {
        "credibility": 1,
        "note": "Anecdotal; supplementary only.",
    },
    "unknown": {"credibility": 1, "note": "Unclassified source; treat with caution."},
}

TREND_WORDS = re.compile(r"\b(trend|trending|current|nowadays|2025|2026|this year)\b", re.I)


def new_log(question: str, context: str = "") -> dict[str, Any]:
    if not question.strip():
        raise ValueError("research question is required")
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "asdi-research-log",
        "question": question,
        "context": context,
        "created": now_iso(),
        "updated": now_iso(),
        "network_used": False,
        "queries": [],
        "sources": [],
        "principles": [],
        "rejected": [],
        "limitations": [],
    }


def plan(question: str, context: str = "", product_type: str = "") -> dict[str, Any]:
    """Produce search queries and an evaluation plan without performing searches."""
    base = question.strip()
    subject = product_type.strip() or "interface"
    queries = [
        f"{base} {subject} design system documentation",
        f"{base} {subject} case study",
        f"{base} {subject} accessibility guidelines",
        f"{base} {subject} interaction patterns",
    ]
    if context.strip():
        queries.append(f"{base} {context.strip()[:80]} examples")
    return {
        "question": question,
        "queries": queries,
        "source_priority": [
            "official design-system documentation and platform guidelines",
            "original project pages and case studies",
            "reputable galleries for discovery only",
            "practitioner articles with concrete reasoning",
            "community discussion as supplementary evidence",
        ],
        "evaluation_criteria": [
            "Is the source primary or derived?",
            "Does it state the context in which the pattern works?",
            "Is the access date recorded?",
            "Is the observation distinct from interpretation?",
            "Does it fit the target product, platform, audience, and accessibility needs?",
        ],
        "warnings": [
            "Gallery popularity is not evidence of usability.",
            "Do not copy distinctive compositions or assets without rights.",
            "Do not claim a trend is current without dated evidence.",
            "If no browser is available, mark the log as offline and use bundled knowledge.",
        ],
        "network_used": False,
    }


def add_source(
    log: dict[str, Any],
    *,
    title: str,
    url: str,
    accessed: str | None = None,
    source_type: str = "unknown",
    notes: str = "",
) -> dict[str, Any]:
    if not re.match(r"^https?://", url):
        raise ValueError("source URL must start with http:// or https://")
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"source_type must be one of {sorted(SOURCE_TYPES)}")
    for existing in log["sources"]:
        if normalize_url(existing["url"]) == normalize_url(url):
            raise ValueError(f"source already recorded: {existing['id']}")
    existing_ids = {source["id"] for source in log["sources"]}
    base_id = slugify(title)[:48] or "source"
    source_id = base_id
    index = 2
    while source_id in existing_ids:
        source_id = f"{base_id}-{index}"
        index += 1
    source = {
        "id": source_id,
        "title": title,
        "url": url,
        "accessed": accessed or now_iso()[:10],
        "source_type": source_type,
        "credibility": SOURCE_TYPES[source_type]["credibility"],
        "credibility_note": SOURCE_TYPES[source_type]["note"],
        "notes": notes,
        "observations": [],
    }
    log["sources"].append(source)
    log["updated"] = now_iso()
    return source


def add_observation(
    log: dict[str, Any],
    source_id: str,
    *,
    statement: str,
    kind: str = "observed",
    confidence: str = "medium",
    relevance: float | None = None,
    evidence: str = "",
) -> dict[str, Any]:
    if kind not in ("observed", "interpretation"):
        raise ValueError("observation kind must be 'observed' or 'interpretation'")
    if confidence not in ("low", "medium", "high"):
        raise ValueError("confidence must be low, medium, or high")
    source = next((item for item in log["sources"] if item["id"] == source_id), None)
    if source is None:
        raise ValueError(f"unknown source: {source_id}")
    observation = {
        "statement": statement,
        "kind": kind,
        "confidence": confidence,
        "relevance": relevance,
        "evidence": evidence,
    }
    source["observations"].append(observation)
    log["updated"] = now_iso()
    return observation


def add_principle(
    log: dict[str, Any],
    *,
    principle: str,
    source_ids: Iterable[str],
    applicability: str,
    confidence: str = "medium",
) -> dict[str, Any]:
    ids = list(source_ids)
    known = {source["id"] for source in log["sources"]}
    missing = [item for item in ids if item not in known]
    if missing:
        raise ValueError(f"unknown source ids: {missing}")
    if confidence not in ("low", "medium", "high"):
        raise ValueError("confidence must be low, medium, or high")
    entry = {
        "principle": principle,
        "sources": ids,
        "applicability": applicability,
        "confidence": confidence,
    }
    log["principles"].append(entry)
    log["updated"] = now_iso()
    return entry


def assess(log: dict[str, Any]) -> dict[str, Any]:
    warnings: list[str] = []
    errors: list[str] = []
    if not log.get("sources"):
        errors.append("no sources recorded")
    for source in log.get("sources", []):
        if not source.get("accessed"):
            warnings.append(f"source {source['id']} has no access date")
        if source.get("source_type") == "reputable-gallery":
            warnings.append(
                f"source {source['id']} is a gallery: use it for discovery, not usability evidence"
            )
        for observation in source.get("observations", []):
            if TREND_WORDS.search(observation.get("statement", "")) and not source.get("accessed"):
                warnings.append(
                    f"source {source['id']} makes a recency claim without an access date"
                )
            if observation.get("kind") == "observed" and not observation.get("evidence"):
                warnings.append(
                    f"observed claim in {source['id']} has no evidence note; describe what was seen"
                )
    for principle in log.get("principles", []):
        if not principle.get("sources"):
            warnings.append("principle has no source attribution")
        if not principle.get("applicability"):
            warnings.append("principle has no applicability statement")
    low_credibility = [
        source for source in log.get("sources", []) if source.get("credibility", 0) <= 1
    ]
    if low_credibility and len(low_credibility) == len(log.get("sources", [])):
        warnings.append("all sources are low-credibility; corroborate with primary documentation")
    if not log.get("principles"):
        warnings.append("no transferable principles extracted yet")
    return {
        "ok": not errors,
        "errors": errors,
        "warnings": sorted(set(warnings)),
        "sources": len(log.get("sources", [])),
        "principles": len(log.get("principles", [])),
        "average_credibility": round(
            sum(s.get("credibility", 0) for s in log.get("sources", []))
            / max(1, len(log.get("sources", []))),
            2,
        ),
        "network_used": bool(log.get("network_used")),
        "offline_note": (
            "No network access was used; this log contains only supplied or bundled sources."
            if not log.get("network_used")
            else "Network access was used by the host agent; verify each URL and access date."
        ),
    }


def to_markdown(log: dict[str, Any]) -> str:
    lines = [
        f"# Research log — {log.get('question', 'untitled')}",
        "",
        f"- Created: {log.get('created', '')}",
        f"- Updated: {log.get('updated', '')}",
        f"- Network used: {'yes' if log.get('network_used') else 'no'}",
        "",
        "## Sources",
        "",
    ]
    if not log.get("sources"):
        lines.append("_No sources recorded. Research was not performed._")
    for source in log.get("sources", []):
        lines.extend(
            [
                f"### {source['title']}",
                "",
                f"- URL: {source['url']}",
                f"- Accessed: {source.get('accessed', 'unknown')}",
                f"- Type: {source['source_type']} (credibility {source['credibility']}/5)",
                f"- Note: {source.get('credibility_note', '')}",
                "",
            ]
        )
        for observation in source.get("observations", []):
            label = "Observed" if observation["kind"] == "observed" else "Interpretation"
            lines.append(
                f"- **{label}** ({observation['confidence']}): {observation['statement']}"
                + (f" — evidence: {observation['evidence']}" if observation.get("evidence") else "")
            )
        lines.append("")
    if log.get("principles"):
        lines.extend(["## Transferable principles", ""])
        for principle in log["principles"]:
            lines.append(
                f"- {principle['principle']} — applies when: {principle['applicability']} "
                f"(sources: {', '.join(principle['sources'])})"
            )
        lines.append("")
    if log.get("rejected"):
        lines.extend(["## Rejected patterns", ""] + [f"- {item}" for item in log["rejected"]] + [""])
    if log.get("limitations"):
        lines.extend(["## Limitations", ""] + [f"- {item}" for item in log["limitations"]] + [""])
    return "\n".join(lines)


def save(log: dict[str, Any], path: Path | str) -> Path:
    return dump_data(Path(path), log, "json")


def load(path: Path | str) -> dict[str, Any]:
    data = load_data(Path(path))
    if not isinstance(data, dict) or data.get("kind") != "asdi-research-log":
        raise ValueError("not an ASDI research log")
    return data
