"""Workflow registry and natural-language workflow selection.

Selection is deterministic and inspectable: trigger phrases are matched with
word boundaries, longer phrases score higher, and specialised workflows receive
a small priority bonus over their generic parents. The result always includes
the score breakdown so an agent can explain why it chose a workflow.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

WORKFLOWS: dict[str, dict[str, Any]] = {
    "create": {
        "id": "create",
        "name": "Create",
        "summary": "Design a new interface or product experience from context.",
        "optional": False,
        "priority": 0,
        "triggers": [
            "create", "design a", "build a", "new interface", "new app", "new dashboard",
            "from scratch", "greenfield", "prototype", "design an interface", "make a landing page",
        ],
        "inputs": {
            "required": ["product purpose", "primary user task", "platform"],
            "optional": ["audience", "brand constraints", "references", "existing stack", "content"],
        },
        "steps": [
            "Establish context: product, audience, task, platform, constraints.",
            "Inspect any provided references and existing assets.",
            "Define a creative direction with an explicit rationale.",
            "Design information architecture and responsive composition before styling.",
            "Define only the tokens and components the product needs.",
            "Implement in the existing stack if requested.",
            "Validate against the brief, anti-slop rules, and critical gates.",
        ],
        "output": ["creative direction", "layout and interaction decisions", "design-system decisions", "risks and assumptions"],
        "failure_handling": [
            "If the product purpose is ambiguous, ask one blocking question rather than inventing a product.",
            "If references are promised but unavailable, proceed with context and state the limitation.",
        ],
        "validation": ["brief coverage", "critical gates", "anti-slop scan", "responsive and state coverage"],
        "capabilities": {"required": [], "enhances": ["vision", "browser", "filesystem", "terminal"]},
    },
    "redesign": {
        "id": "redesign",
        "name": "Redesign",
        "summary": "Replace a generic, outdated, or inconsistent visual direction while preserving function.",
        "optional": False,
        "priority": 1,
        "triggers": [
            "redesign", "re-design", "revamp", "refresh the design", "modernise", "modernize",
            "looks generic", "too generic", "make it distinctive", "visual overhaul", "restyle",
        ],
        "inputs": {
            "required": ["current interface or description", "reason for redesign"],
            "optional": ["brand constraints", "references", "analytics or user feedback", "stack"],
        },
        "steps": [
            "Inspect the current UI and record what already works.",
            "Separate structural, visual, content, and interaction problems.",
            "Identify generic patterns with the anti-slop engine.",
            "Extract reference DNA if references exist; resolve conflicts explicitly.",
            "Propose a coherent replacement direction tied to product context.",
            "Implement incrementally in the existing stack.",
            "Compare before and after; detect regressions.",
        ],
        "output": ["diagnosis", "new direction", "implementation changes", "before/after comparison"],
        "failure_handling": [
            "If no current UI is available, downgrade to CREATE and say so.",
            "If the redesign would remove required functionality, stop and ask.",
        ],
        "validation": ["critical gates preserved", "benchmark comparison", "no new critical failures"],
        "capabilities": {"required": [], "enhances": ["vision", "browser", "filesystem", "terminal"]},
    },
    "audit": {
        "id": "audit",
        "name": "Audit",
        "summary": "Inspect an interface and report evidence-based strengths, issues, and priorities.",
        "optional": False,
        "priority": 0,
        "triggers": [
            "audit", "review this ui", "critique", "evaluate this design", "what is wrong with",
            "design review", "assess this interface", "feedback on this design",
        ],
        "inputs": {
            "required": ["interface evidence (code, screenshot, or description)"],
            "optional": ["target audience", "platform", "accessibility level", "benchmark history"],
        },
        "steps": [
            "Inspect the interface in the states and sizes actually available.",
            "Record observations with evidence and confidence.",
            "Run the anti-slop engine where structured evidence exists.",
            "Separate critical usability/accessibility failures from aesthetic preferences.",
            "Prioritise by severity and user impact.",
            "Recommend specific fixes and verification steps.",
        ],
        "output": ["prioritised findings", "evidence and severity", "recommended fixes", "limitations"],
        "failure_handling": [
            "Without rendering or screenshots, restrict claims to source-level checks.",
            "Never produce a numeric score without evidence.",
        ],
        "validation": ["every finding has evidence", "critical gates evaluated", "untested areas disclosed"],
        "capabilities": {"required": [], "enhances": ["vision", "browser", "filesystem", "terminal"]},
    },
    "improve": {
        "id": "improve",
        "name": "Improve",
        "summary": "Make targeted improvements while preserving the current identity.",
        "optional": False,
        "priority": 0,
        "triggers": [
            "improve", "polish", "refine", "tighten", "fix the spacing", "fix the typography",
            "make it more usable", "small changes", "enhance without changing",
        ],
        "inputs": {
            "required": ["target component or experience", "current implementation or description"],
            "optional": ["specific complaint", "success metric", "constraints"],
        },
        "steps": [
            "Locate the exact component or flow to improve.",
            "State what must not change.",
            "Make the smallest coherent set of changes.",
            "Verify adjacent states and responsive behaviour.",
            "Report what changed and what was intentionally left alone.",
        ],
        "output": ["focused changes", "preserved-identity notes", "verification results"],
        "failure_handling": [
            "If the requested improvement conflicts with accessibility, explain the conflict and propose a compliant alternative.",
        ],
        "validation": ["identity preserved", "no regression in adjacent states", "critical gates hold"],
        "capabilities": {"required": [], "enhances": ["filesystem", "terminal", "vision"]},
    },
    "refactor": {
        "id": "refactor",
        "name": "Refactor",
        "summary": "Improve UI implementation quality without changing intended appearance or behaviour.",
        "optional": False,
        "priority": 0,
        "triggers": [
            "refactor", "clean up the css", "reduce duplication", "extract components",
            "technical debt", "restructure the styles", "componentise", "componentize",
        ],
        "inputs": {
            "required": ["existing source code"],
            "optional": ["tests", "style guide", "performance concerns"],
        },
        "steps": [
            "Read the current implementation and record observable behaviour.",
            "Identify duplication, fragile selectors, inconsistent tokens, and accessibility defects.",
            "Refactor incrementally, preserving rendered appearance unless visual change is requested.",
            "Run available lint, type, build, and test commands.",
            "Compare behaviour before and after.",
        ],
        "output": ["refactoring plan", "code changes", "checks run", "behaviour comparison"],
        "failure_handling": [
            "If no test or build tooling exists, state that behaviour preservation is unverified.",
            "Do not rewrite unrelated modules.",
        ],
        "validation": ["build/lint/tests pass when available", "no unintended visual change", "accessibility improved or preserved"],
        "capabilities": {"required": ["filesystem"], "enhances": ["terminal"]},
    },
    "design-system": {
        "id": "design-system",
        "name": "Design system",
        "summary": "Define or evolve tokens, typography, components, states, and usage rules.",
        "optional": False,
        "priority": 1,
        "triggers": [
            "design system", "design tokens", "token system", "component library", "style guide",
            "typography scale", "colour system", "color system", "theme tokens", "design language",
        ],
        "inputs": {
            "required": ["product context", "existing UI or brand constraints"],
            "optional": ["current tokens", "component inventory", "platform targets", "accessibility level"],
        },
        "steps": [
            "Inventory existing patterns and inconsistencies.",
            "Define semantic roles before raw values.",
            "Generate only needed token groups; validate contrast and scale.",
            "Specify component variants, states, and responsive rules.",
            "Export tokens and usage documentation.",
            "Document migration steps for existing UI.",
        ],
        "output": ["token specification", "exports (JSON/CSS/SCSS/Tailwind)", "component contracts", "documentation"],
        "failure_handling": [
            "If brand values are unknown, do not invent them; mark them as required input.",
        ],
        "validation": ["contrast checks pass", "no orphan tokens", "states documented", "reduced motion defined"],
        "capabilities": {"required": [], "enhances": ["filesystem"]},
    },
    "reference-analysis": {
        "id": "reference-analysis",
        "name": "Reference analysis",
        "summary": "Analyse one or more references independently and record evidence.",
        "optional": True,
        "priority": 2,
        "triggers": [
            "analyse this screenshot", "analyze this screenshot", "analyse these screenshots",
            "analyze these screenshots", "what does this design do", "break down this design",
            "reference analysis", "inspect this moodboard", "look at this url",
            "analyze this url", "analyse this url", "this website", "website url", "analyze this image",
            "analyse this image",
        ],
        "inputs": {
            "required": ["reference material"],
            "optional": ["target project context", "aspects to focus on"],
        },
        "steps": [
            "Confirm which capabilities are actually available (vision, browser).",
            "Analyse each reference independently before comparing.",
            "Separate observed facts from interpretations and label confidence.",
            "Record composition, typography, colour roles, imagery, components, interaction clues, risks.",
            "Summarise transferable principles and unsuitable traits.",
        ],
        "output": ["per-reference observations", "confidence labels", "transferable principles", "risks"],
        "failure_handling": [
            "No vision: ask for a written description or source code; do not pretend to see images.",
            "No browser: ask for screenshots or exported HTML; do not pretend to browse.",
            "Conflicting references: record the conflict instead of averaging.",
        ],
        "validation": ["facts vs inference separated", "no invented exact values", "source attribution recorded"],
        "capabilities": {"required": [], "enhances": ["vision", "browser"]},
    },
    "design-dna-extraction": {
        "id": "design-dna-extraction",
        "name": "Design DNA extraction",
        "summary": "Produce a structured, confidence-labelled DNA profile from evidence.",
        "optional": True,
        "priority": 2,
        "triggers": [
            "design dna", "extract dna", "dna profile", "capture the style", "design fingerprint",
            "codify this design",
        ],
        "inputs": {
            "required": ["reference material or observations"],
            "optional": ["target platform", "aspects to prioritise"],
        },
        "steps": [
            "Collect observations with evidence type and source id.",
            "Map observations to Design DNA fields; leave everything else unknown.",
            "Assess coverage-based confidence.",
            "Validate the profile against the schema.",
            "Export JSON or YAML and link it to the reference collection.",
        ],
        "output": ["design-dna.json or .yaml", "confidence assessment", "unknowns list"],
        "failure_handling": [
            "Insufficient evidence: return a low-confidence profile with explicit unknowns instead of guessing.",
        ],
        "validation": ["schema valid", "no fabricated fonts/colours", "sources attributed"],
        "capabilities": {"required": [], "enhances": ["vision", "browser", "filesystem"]},
    },
    "multi-reference-fusion": {
        "id": "multi-reference-fusion",
        "name": "Multi-reference fusion",
        "summary": "Merge several reference profiles into one direction with conflicts made explicit.",
        "optional": True,
        "priority": 2,
        "triggers": [
            "combine these references", "merge these styles", "fuse these designs", "blend these references",
            "multiple references", "several screenshots", "three screenshots", "conflicting references",
        ],
        "inputs": {
            "required": ["two or more analysed references"],
            "optional": ["priority order", "explicit exclusions", "brand constraints"],
        },
        "steps": [
            "Validate each profile independently.",
            "Merge with an explicit strategy (primary, consensus, or strict).",
            "List conflicts with their values and source references.",
            "Resolve each conflict with a stated rationale; never average silently.",
            "Add an original organising idea rather than a composite of surfaces.",
        ],
        "output": ["merged profile", "conflict list", "resolution rationale", "uncertainties"],
        "failure_handling": [
            "Strict strategy with unresolved conflicts: stop and ask for a priority decision.",
        ],
        "validation": ["every conflict resolved or escalated", "no reference copied wholesale", "schema valid"],
        "capabilities": {"required": [], "enhances": ["vision", "browser", "filesystem"]},
    },
    "design-comparison": {
        "id": "design-comparison",
        "name": "Design comparison",
        "summary": "Compare two designs or DNA profiles and detect regressions.",
        "optional": True,
        "priority": 2,
        "triggers": [
            "compare these designs", "before and after", "which version is better", "compare dna",
            "design diff", "did it regress", "compare screenshots",
        ],
        "inputs": {
            "required": ["two designs, profiles, or evaluations"],
            "optional": ["evaluation weights", "regression threshold"],
        },
        "steps": [
            "Normalise both inputs to comparable structures.",
            "Diff dimensions and gates.",
            "Distinguish improvement from change.",
            "Flag regressions and new critical failures.",
            "Report verdict with evidence.",
        ],
        "output": ["diff", "regression list", "verdict"],
        "failure_handling": [
            "If inputs are not comparable, say which dimensions cannot be compared and why.",
        ],
        "validation": ["comparison uses same dimensions", "regressions thresholded", "critical failures surfaced"],
        "capabilities": {"required": [], "enhances": ["vision", "filesystem"]},
    },
    "accessibility-audit": {
        "id": "accessibility-audit",
        "name": "Accessibility audit",
        "summary": "Evidence-based accessibility review with severity and remediation.",
        "optional": True,
        "priority": 3,
        "triggers": [
            "accessibility audit", "a11y", "wcag", "screen reader", "keyboard navigation",
            "contrast check", "accessible", "aria", "focus states", "accessibility",
        ],
        "inputs": {
            "required": ["source code, rendered screenshots, or interactive access"],
            "optional": ["target WCAG level", "assistive technology used", "known issues"],
        },
        "steps": [
            "Check semantics, names, roles, and landmarks in source where available.",
            "Check contrast for declared colour pairs.",
            "Check keyboard reachability and focus order where testable.",
            "Check responsive and zoom behaviour where testable.",
            "Separate automated checks from manual verification requirements.",
            "Report severity, evidence, and remediation.",
        ],
        "output": ["findings with WCAG references", "verification status", "remediation steps"],
        "failure_handling": [
            "Never claim a screen-reader or keyboard test that was not performed.",
            "If only a screenshot exists, limit findings to visible contrast and layout.",
        ],
        "validation": ["every finding evidence-backed", "unverified areas listed", "no false compliance claim"],
        "capabilities": {"required": [], "enhances": ["filesystem", "terminal", "browser", "vision"]},
    },
    "responsive-audit": {
        "id": "responsive-audit",
        "name": "Responsive audit",
        "summary": "Review layout and interaction behaviour across viewports and input methods.",
        "optional": True,
        "priority": 3,
        "triggers": [
            "responsive", "mobile layout", "breakpoints", "tablet", "small screen", "viewport",
            "does it work on mobile", "mobile audit",
        ],
        "inputs": {
            "required": ["source code or rendered views at multiple sizes"],
            "optional": ["target devices", "analytics on viewport mix"],
        },
        "steps": [
            "Identify breakpoints and layout primitives from source.",
            "Check content reflow, overflow, tap targets, and navigation at each size.",
            "Check orientation, zoom, and long-content behaviour where testable.",
            "Distinguish mobile-specific design from a shrunken desktop layout.",
            "Report issues with viewport evidence.",
        ],
        "output": ["viewport findings", "breakpoint recommendations", "untested sizes"],
        "failure_handling": [
            "Without rendered views, analyse source and clearly mark behaviour as inferred.",
        ],
        "validation": ["no desktop-only assumptions", "tap targets checked", "overflow risks identified"],
        "capabilities": {"required": [], "enhances": ["browser", "vision", "filesystem", "terminal"]},
    },
    "design-research": {
        "id": "design-research",
        "name": "Design research",
        "summary": "Optional, source-attributed research using available browser/search tools.",
        "optional": True,
        "priority": 2,
        "triggers": [
            "research", "find inspiration", "look for examples", "what are competitors doing",
            "current trends", "awwwards", "dribbble", "behance", "reference sites",
        ],
        "inputs": {
            "required": ["research question", "target context"],
            "optional": ["source constraints", "recency requirement"],
        },
        "steps": [
            "Translate the brief into focused queries.",
            "Prefer primary sources and official guidelines.",
            "Record title, URL, access date, observation, and confidence.",
            "Separate observed facts from interpretation.",
            "Evaluate transferability and reject trend-chasing.",
        ],
        "output": ["research log", "transferable principles", "rejected patterns", "limitations"],
        "failure_handling": [
            "No browser/search: use bundled knowledge and say research was not performed.",
            "Never invent sources, URLs, or trend claims.",
        ],
        "validation": ["sources attributed with access dates", "facts vs interpretation", "relevance argued"],
        "capabilities": {"required": [], "enhances": ["browser"]},
    },
    "design-system-migration": {
        "id": "design-system-migration",
        "name": "Design-system migration",
        "summary": "Move an existing interface onto a new token and component system safely.",
        "optional": True,
        "priority": 3,
        "triggers": [
            "migrate to design system", "design system migration", "adopt tokens", "replace hardcoded values",
            "token migration", "move to tailwind", "theme migration", "component migration", "migrate", "migration",
        ],
        "inputs": {
            "required": ["current implementation", "target system or tokens"],
            "optional": ["test coverage", "rollout constraints", "visual regression tooling"],
        },
        "steps": [
            "Inventory current values and map them to semantic target tokens.",
            "Identify unmapped and conflicting values; do not force a lossy mapping.",
            "Migrate incrementally with visual checks at each step.",
            "Preserve behaviour and accessibility; watch for contrast regressions.",
            "Document deprecations and remaining exceptions.",
        ],
        "output": ["mapping table", "migration changes", "exceptions", "verification results"],
        "failure_handling": [
            "If target tokens cannot represent a needed value, report the gap instead of inventing tokens.",
        ],
        "validation": ["no visual regression where preservation is required", "contrast holds", "unmapped values documented"],
        "capabilities": {"required": ["filesystem"], "enhances": ["terminal", "vision", "browser"]},
    },
}

CAPABILITIES = ("vision", "browser", "filesystem", "terminal", "image-generation")

_FALLBACK_MESSAGES = {
    "vision": "Image input is unavailable. Ask for a written description, source code, or design tokens instead of pretending to see the image.",
    "browser": "Browser access is unavailable. Ask for screenshots or exported HTML/source; do not claim to have visited the URL.",
    "filesystem": "Filesystem access is unavailable. Work from pasted snippets and return proposed changes as text.",
    "terminal": "Terminal access is unavailable. Do not claim builds, lint, tests, or rendered screenshots were run.",
    "image-generation": "Image generation is unavailable. Specify art direction in text or request assets from the user.",
}


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def select(request: str, capabilities: Iterable[str] | None = None) -> dict[str, Any]:
    """Select the most likely workflow from a natural-language request."""
    if not isinstance(request, str) or not request.strip():
        raise ValueError("request must be a non-empty string")
    text = _normalise(request)
    words = set(re.findall(r"[a-z0-9]+", text))
    scores: dict[str, dict[str, Any]] = {}
    for workflow_id, workflow in WORKFLOWS.items():
        matched: list[str] = []
        score = 0
        for trigger in workflow["triggers"]:
            trigger_text = trigger.lower()
            if re.search(rf"(?<![a-z0-9]){re.escape(trigger_text)}(?![a-z0-9])", text):
                matched.append(trigger)
                score += len(trigger_text.split()) + 1
            elif len(trigger_text.split()) == 1 and trigger_text in words:
                matched.append(trigger)
                score += 2
        if "-" in workflow_id and workflow_id in text:
            score += 4
            matched.append(workflow_id)
        if matched:
            scores[workflow_id] = {
                "score": score + workflow["priority"],
                "matched": sorted(set(matched)),
                "priority": workflow["priority"],
            }
    if not scores:
        chosen = "create"
        return {
            "workflow": chosen,
            "name": WORKFLOWS[chosen]["name"],
            "confidence": "low",
            "scores": {},
            "alternatives": [],
            "reason": "No workflow-specific signal found; defaulting to CREATE. Confirm the intent with the user.",
            "capability_notes": [],
            "clarifying_question": "Do you want a new design, a redesign, an audit, or a design system?",
        }
    ordered = sorted(scores.items(), key=lambda item: (-item[1]["score"], item[0]))
    chosen_id, chosen = ordered[0]
    runner_up = ordered[1][1]["score"] if len(ordered) > 1 else 0
    margin = chosen["score"] - runner_up
    if chosen["score"] >= 8 and margin >= 3:
        confidence = "high"
    elif chosen["score"] >= 4:
        confidence = "medium"
    else:
        confidence = "low"
    provided = set(capabilities or [])
    notes = []
    if capabilities is not None:
        for capability in WORKFLOWS[chosen_id]["capabilities"].get("required", []):
            if capability not in provided:
                notes.append(
                    f"Workflow requires {capability!r}. {_FALLBACK_MESSAGES.get(capability, '')}"
                )
        has_url = bool(re.search(r"https?://", text))
        has_image = bool(re.search(r"\b(screenshot|image|mockup|moodboard|photo)\b", text))
        if has_url and "browser" not in provided:
            notes.append(f"URL mentioned without browser access. {_FALLBACK_MESSAGES['browser']}")
        if has_image and "vision" not in provided:
            notes.append(f"Image material mentioned without vision access. {_FALLBACK_MESSAGES['vision']}")
    return {
        "workflow": chosen_id,
        "name": WORKFLOWS[chosen_id]["name"],
        "confidence": confidence,
        "scores": {key: value["score"] for key, value in ordered},
        "matched": chosen["matched"],
        "alternatives": [
            {"workflow": key, "score": value["score"], "matched": value["matched"]}
            for key, value in ordered[1:4]
        ],
        "reason": (
            f"Matched {', '.join(chosen['matched'][:6])}; "
            f"score {chosen['score']} vs next {runner_up}."
        ),
        "capability_notes": notes,
        "clarifying_question": (
            "Both workflows are plausible; confirm whether you want analysis or implementation."
            if confidence == "low" and margin <= 1
            else ""
        ),
    }


def get(workflow_id: str) -> dict[str, Any]:
    if workflow_id not in WORKFLOWS:
        raise KeyError(f"unknown workflow: {workflow_id}")
    return WORKFLOWS[workflow_id]


def list_workflows(primary_only: bool = False) -> list[dict[str, Any]]:
    items = list(WORKFLOWS.values())
    if primary_only:
        items = [item for item in items if not item["optional"]]
    return items


def capability_matrix() -> dict[str, Any]:
    matrix: dict[str, Any] = {}
    for capability in CAPABILITIES:
        supported = [
            workflow_id
            for workflow_id, workflow in WORKFLOWS.items()
            if capability in workflow["capabilities"].get("enhances", [])
        ]
        required = [
            workflow_id
            for workflow_id, workflow in WORKFLOWS.items()
            if capability in workflow["capabilities"].get("required", [])
        ]
        matrix[capability] = {
            "enhances": supported,
            "required_by": required,
            "fallback": _FALLBACK_MESSAGES[capability],
        }
    return matrix
