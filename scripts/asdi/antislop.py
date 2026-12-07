"""Systematic anti-slop evaluation.

The engine accepts either a structured UI inventory (JSON) or HTML source. It
produces evidence-backed findings, each with an ID, severity, evidence, reason,
suggested correction, confidence, and context notes.

Design rules are warnings, not automatic violations: every rule can be
justified away by a documented rationale in the project context. Nothing here
renders a page or judges taste; it measures observable signals and states its
limits.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable

from .util import contrast_ratio, parse_color, safe_read_text

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
SEVERITY_LABEL = {0: "critical", 1: "high", 2: "medium", 3: "low", 4: "info"}

GENERIC_COPY = [
    r"\bunlock (your|the) (potential|power)\b",
    r"\b(take|bring) your (business|idea|product) to the next level\b",
    r"\b(elevate|supercharge|revolutioni[sz]e|transform) your\b",
    r"\bseamless(ly)? (integrat|connect|workflow|experience)",
    r"\bgame[- ]chang(er|ing)\b",
    r"\bcutting[- ]edge\b",
    r"\bstate[- ]of[- ]the[- ]art\b",
    r"\bnext[- ]generation\b",
    r"\bempower(ing)? (teams|businesses|you)\b",
    r"\btrusted by (thousands|millions|leading)\b",
    r"\bthe future of \w+\b",
    r"\bwork smarter,? not harder\b",
]

PLACEHOLDER_COPY = [
    r"\blorem ipsum\b",
    r"\byour (headline|tagline|text) here\b",
    r"\bfeature (one|two|three)\b",
    r"\bcompany name\b",
    r"\bjohn doe\b",
    r"\bjane doe\b",
    r"\bexample\.com\b",
    r"\bplaceholder\b",
]

SUSPICIOUS_STATS = re.compile(
    r"\b(\d{2,3}(?:\.\d)?%|\d+x|\d+(?:,\d{3})*\+|\$\d+(?:\.\d+)?[BMK])\b", re.I
)
ATTRIBUTION_HINT = re.compile(
    r"\b(ceo|cto|founder|director|manager|lead|head of|engineer|designer|"
    r"customer|client|user|at [A-Z][\w&.-]+)\b"
)

DECORATIVE_TYPES = {"blob", "glow", "decoration", "decoration-blob", "noise", "particle", "sparkle"}


class ContextProfile:
    """Product context and documented intentional deviations."""

    def __init__(self, data: dict[str, Any] | None = None):
        data = data or {}
        self.data = data
        self.product_type = str(data.get("product_type", "unknown")).lower()
        self.platform = str(data.get("platform", "unknown")).lower()
        self.is_marketing = bool(data.get("is_marketing", False))
        self.audience = data.get("audience")
        self.deviations: list[dict[str, Any]] = []
        for item in data.get("intentional_deviations", []) or []:
            if isinstance(item, str):
                self.deviations.append({"pattern": item, "rationale": ""})
            elif isinstance(item, dict) and item.get("pattern"):
                self.deviations.append(item)
        for tag in data.get("brand_justification", []) or []:
            if not any(d["pattern"] == tag for d in self.deviations):
                self.deviations.append({"pattern": tag, "rationale": "listed in brand_justification"})

    def justification(self, tags: Iterable[str]) -> dict[str, Any] | None:
        for deviation in self.deviations:
            pattern = str(deviation.get("pattern", "")).lower()
            if pattern in {t.lower() for t in tags}:
                return deviation
        return None


# --------------------------------------------------------------------------
# HTML inventory
# --------------------------------------------------------------------------

class _InventoryParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.title = ""
        self.has_viewport = False
        self.headings: list[tuple[int, str]] = []
        self.buttons: list[dict[str, Any]] = []
        self.links: list[dict[str, Any]] = []
        self.images: list[dict[str, Any]] = []
        self.inputs: list[dict[str, Any]] = []
        self.labels_for: set[str] = set()
        self.classes: list[str] = []
        self.inline_styles: list[str] = []
        self.css = ""
        self.text_parts: list[str] = []
        self.sections: list[str] = []
        self.tabindex_positive = 0
        self.scripts = 0
        self.iframes = 0
        self.videos = 0
        self.autoplay = 0
        self._stack: list[dict[str, Any]] = []
        self._in_style = False
        self._in_script = False
        self._in_title = False
        self._current_heading: dict[str, Any] | None = None
        self._current_button: dict[str, Any] | None = None
        self._current_link: dict[str, Any] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k.lower(): (v or "") for k, v in attrs}
        classes = attr.get("class", "")
        tokens = classes.split()
        self.classes.extend(tokens)
        if attr.get("style"):
            self.inline_styles.append(attr["style"])
        if tag == "html" and attr.get("lang"):
            self.lang = attr["lang"]
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and attr.get("name", "").lower() == "viewport":
            self.has_viewport = "width=device-width" in attr.get("content", "").replace(" ", "").lower()
        elif tag == "style":
            self._in_style = True
        elif tag == "script":
            self.scripts += 1
            self._in_script = True
        elif tag == "iframe":
            self.iframes += 1
        elif tag == "video":
            self.videos += 1
            if "autoplay" in attr:
                self.autoplay += 1
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._current_heading = {"level": int(tag[1]), "text": []}
        elif tag == "button":
            self._current_button = {
                "text": [],
                "aria_label": attr.get("aria-label", ""),
                "title": attr.get("title", ""),
                "type": attr.get("type", ""),
                "classes": tokens,
                "style": attr.get("style", ""),
                "disabled": "disabled" in attr,
            }
        elif tag == "a":
            self._current_link = {
                "text": [],
                "aria_label": attr.get("aria-label", ""),
                "href": attr.get("href", ""),
                "classes": tokens,
                "role": attr.get("role", ""),
            }
        elif tag == "img":
            self.images.append(
                {
                    "alt": attr.get("alt"),
                    "src": attr.get("src", ""),
                    "role": attr.get("role", ""),
                    "aria_hidden": attr.get("aria-hidden", ""),
                }
            )
        elif tag == "input":
            self.inputs.append(
                {
                    "type": attr.get("type", "text").lower(),
                    "id": attr.get("id", ""),
                    "aria_label": attr.get("aria-label", ""),
                    "aria_labelledby": attr.get("aria-labelledby", ""),
                    "placeholder": attr.get("placeholder", ""),
                }
            )
        elif tag == "label" and attr.get("for"):
            self.labels_for.add(attr["for"])
        elif tag == "section" or tag == "header" or tag == "footer" or tag == "main":
            self.sections.append(" ".join(tokens) or tag)
        elif tag == "div" and any(
            token in {"hero", "features", "testimonials", "pricing", "faq", "logos", "cta", "footer"}
            for token in tokens
        ):
            self.sections.append(" ".join(tokens))
        if attr.get("tabindex", "").isdigit() and int(attr["tabindex"]) > 0:
            self.tabindex_positive += 1
        self._stack.append({"tag": tag, "attrs": attr})

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "style":
            self._in_style = False
        elif tag == "script":
            self._in_script = False
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._current_heading:
            self.headings.append(
                (self._current_heading["level"], " ".join(self._current_heading["text"]).strip())
            )
            self._current_heading = None
        elif tag == "button" and self._current_button:
            self._current_button["text"] = " ".join(self._current_button["text"]).strip()
            self.buttons.append(self._current_button)
            self._current_button = None
        elif tag == "a" and self._current_link:
            self._current_link["text"] = " ".join(self._current_link["text"]).strip()
            self.links.append(self._current_link)
            self._current_link = None
        if self._stack:
            self._stack.pop()

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.css += data + "\n"
            return
        if self._in_script:
            return
        if self._in_title:
            self.title += data.strip()
            return
        if self._current_heading is not None:
            self._current_heading["text"].append(data)
        if self._current_button is not None:
            self._current_button["text"].append(data)
        if self._current_link is not None:
            self._current_link["text"].append(data)
        stripped = data.strip()
        if stripped:
            self.text_parts.append(stripped)


def html_inventory(html: str) -> dict[str, Any]:
    parser = _InventoryParser()
    parser.feed(html)
    parser.close()
    css_all = parser.css + "\n" + "\n".join(parser.inline_styles)
    body_text = " ".join(parser.text_parts)
    class_tokens = [c.lower() for c in parser.classes]
    section_text = " ".join(parser.sections).lower()
    heading_levels = [level for level, _ in parser.headings]

    def count_css(pattern: str) -> int:
        return len(re.findall(pattern, css_all, re.I))

    metrics = {
        "gradients": count_css(r"(?:linear|radial|conic)-gradient\s*\("),
        "glass_panels": count_css(r"backdrop-filter\s*:|backdrop-blur")
        + sum(1 for c in class_tokens if "backdrop-blur" in c),
        "pill_buttons": sum(
            1
            for b in parser.buttons
            if "rounded-full" in " ".join(b["classes"]).lower()
            or "border-radius: 9999px" in b["style"].replace(" ", "")
            or "pill" in " ".join(b["classes"]).lower()
        ),
        "animations": count_css(r"animation\s*:")
        + sum(1 for c in class_tokens if c.startswith("animate-")),
        "keyframe_sets": count_css(r"@keyframes"),
        "card_grids": sum(
            1 for c in class_tokens if c in ("grid-cols-2", "grid-cols-3", "grid-cols-4")
        ),
        "cards": sum(1 for c in class_tokens if c in ("card", "rounded-2xl", "rounded-xl")),
        "decorative": sum(
            1 for c in class_tokens if any(d in c for d in ("blob", "glow", "noise", "particle"))
        ),
        "distinct_section_types": len(
            {
                name
                for name in ("hero", "features", "testimonials", "pricing", "faq", "logos", "cta")
                if name in section_text
            }
        ),
        "has_reduced_motion": bool(re.search(r"prefers-reduced-motion", css_all, re.I)),
        "parallax": len(re.findall(r"parallax|scroll-hijack|scroll-snap-type", css_all + body_text, re.I)),
        "cursor_effect": len(re.findall(r"cursor-(?:follow|blob|glow)|custom-cursor", css_all + body_text, re.I)),
        "text_blocks": len(parser.text_parts),
    }
    sections = []
    for token in parser.sections:
        lowered = token.lower()
        for name in ("hero", "features", "testimonials", "pricing", "faq", "logos", "cta"):
            if name in lowered:
                sections.append({"id": name, "type": name, "heading": ""})
                break
        else:
            sections.append({"id": "section", "type": "section", "heading": ""})
    # Headings are stronger evidence than utility class names for section intent.
    for _, text in parser.headings:
        lowered = text.lower()
        for name, keywords in {
            "hero": ("hero", "welcome"),
            "features": ("features", "what you get", "capabilities"),
            "testimonials": ("testimonials", "customers say", "reviews"),
            "pricing": ("pricing", "plans"),
            "faq": ("faq", "questions"),
            "logos": ("trusted by", "our customers"),
        }.items():
            if any(keyword in lowered for keyword in keywords) and not any(
                s["type"] == name for s in sections
            ):
                sections.append({"id": name, "type": name, "heading": text})
                break

    components = []
    for index, button in enumerate(parser.buttons):
        components.append(
            {
                "id": f"button-{index}",
                "type": "button",
                "label": button["text"] or button["aria_label"],
                "props": {
                    "pill": "rounded-full" in " ".join(button["classes"]).lower(),
                    "icon_only": not (button["text"] or button["aria_label"] or button["title"]),
                },
            }
        )
    a11y = {
        "lang": parser.lang,
        "title": parser.title,
        "viewport": parser.has_viewport,
        "heading_levels": heading_levels,
        "images_missing_alt": [
            img["src"] for img in parser.images if img["alt"] is None and img["aria_hidden"] != "true"
        ],
        "images": len(parser.images),
        "unlabeled_inputs": [
            inp
            for inp in parser.inputs
            if inp["type"] not in ("hidden", "submit", "button", "reset")
            and not inp["aria_label"]
            and not inp["aria_labelledby"]
            and not (inp["id"] and inp["id"] in parser.labels_for)
        ],
        "inputs": len(parser.inputs),
        "empty_buttons": sum(
            1 for b in parser.buttons if not (b["text"] or b["aria_label"] or b["title"])
        ),
        "empty_links": sum(
            1
            for link in parser.links
            if not (link["text"] or link["aria_label"]) and not link["href"].startswith("#")
        ),
        "links": len(parser.links),
        "positive_tabindex": parser.tabindex_positive,
        "iframes": parser.iframes,
        "videos_autoplay": parser.autoplay,
        "scripts": parser.scripts,
    }
    a11y["has_main"] = bool(re.search(r"<main[\s>]", html, re.I))
    a11y["has_nav"] = bool(re.search(r"<nav[\s>]", html, re.I))
    return {
        "kind": "html",
        "name": parser.title or "HTML source",
        "sections": sections,
        "components": components,
        "copy": [body_text],
        "metrics": metrics,
        "a11y": a11y,
        "tokens": {},
    }


# --------------------------------------------------------------------------
# Descriptor normalisation
# --------------------------------------------------------------------------

def descriptor_inventory(descriptor: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(descriptor, dict):
        raise TypeError("descriptor must be an object")
    sections = []
    for index, section in enumerate(descriptor.get("sections", []) or []):
        if isinstance(section, str):
            sections.append({"id": f"section-{index}", "type": section, "heading": ""})
        elif isinstance(section, dict):
            sections.append(
                {
                    "id": str(section.get("id") or f"section-{index}"),
                    "type": str(section.get("type", "section")).lower(),
                    "heading": section.get("heading", ""),
                    "items": section.get("items"),
                    "props": section.get("props", {}) or {},
                }
            )
    components = []
    for index, component in enumerate(descriptor.get("components", []) or []):
        if isinstance(component, str):
            components.append({"id": f"component-{index}", "type": component, "props": {}})
        elif isinstance(component, dict):
            components.append(
                {
                    "id": str(component.get("id") or f"component-{index}"),
                    "type": str(component.get("type", "component")).lower(),
                    "label": component.get("label", ""),
                    "states": component.get("states", []) or [],
                    "props": component.get("props", {}) or {},
                }
            )
    copy_blocks = [str(c) for c in descriptor.get("copy", []) or []]
    for section in sections:
        if section.get("heading"):
            copy_blocks.append(str(section["heading"]))
        if section.get("items") and isinstance(section["items"], str):
            copy_blocks.append(section["items"])
    metrics = dict(descriptor.get("metrics") or {})

    def bump(name: str, amount: int = 1) -> None:
        metrics[name] = int(metrics.get(name, 0)) + amount

    section_types = [s["type"] for s in sections]
    metrics.setdefault("distinct_section_types", len(set(section_types)))
    metrics.setdefault("card_grids", sum(1 for t in section_types if "card" in t or "grid" in t))
    metrics.setdefault("cards", sum(
        int(s.get("items") or 0) if isinstance(s.get("items"), int) else 0
        for s in sections
        if "card" in s["type"] or "feature" in s["type"]
    ))
    for section in sections:
        props = section.get("props") or {}
        if props.get("gradient"):
            bump("gradients")
        if props.get("glass") or props.get("glassmorphism"):
            bump("glass_panels")
        if props.get("animation") or props.get("parallax"):
            bump("animations")
    for component in components:
        props = component.get("props") or {}
        ctype = component["type"]
        if props.get("pill") or ctype == "pill":
            bump("pill_buttons")
        if props.get("gradient"):
            bump("gradients")
        if props.get("glass"):
            bump("glass_panels")
        if props.get("animation") or ctype == "animated":
            bump("animations")
        if ctype in DECORATIVE_TYPES:
            bump("decorative")
    for key, default in (
        ("gradients", 0),
        ("glass_panels", 0),
        ("pill_buttons", 0),
        ("animations", 0),
        ("decorative", 0),
        ("parallax", 0),
        ("cursor_effect", 0),
        ("has_reduced_motion", False),
    ):
        metrics.setdefault(key, default)
    return {
        "kind": "descriptor",
        "name": descriptor.get("name") or descriptor.get("screen") or "UI inventory",
        "sections": sections,
        "components": components,
        "copy": copy_blocks,
        "metrics": metrics,
        "a11y": descriptor.get("a11y") or {},
        "tokens": descriptor.get("tokens") or {},
        "platform": descriptor.get("platform"),
        "product_type": descriptor.get("product_type"),
    }


# --------------------------------------------------------------------------
# Findings
# --------------------------------------------------------------------------

class _Report:
    def __init__(self, inv: dict[str, Any], context: ContextProfile):
        self.inv = inv
        self.context = context
        self.findings: list[dict[str, Any]] = []
        self._seen: set[str] = set()
        self.limitations: list[str] = [
            "Static inspection only: no rendering, screenshot comparison, or interaction testing was performed.",
            "Severity reflects likely user impact from available evidence, not a definitive verdict.",
        ]

    def add(
        self,
        rule: str,
        title: str,
        *,
        component: str,
        severity: str,
        evidence: str,
        reason: str,
        suggestion: str,
        confidence: str,
        suppressible_by: Iterable[str] = (),
        context_note: str = "",
    ) -> None:
        finding_id = f"{rule}:{component}"
        if finding_id in self._seen:
            return
        self._seen.add(finding_id)
        original = severity
        suppressed = False
        deviation = self.context.justification(suppressible_by) if suppressible_by else None
        if deviation is not None:
            suppressed = True
            severity = "info"
            context_note = (
                f"Documented rationale found for {deviation.get('pattern')!r}: "
                f"{deviation.get('rationale') or 'no rationale supplied'}. "
                "Kept as informational; verify the rationale still holds."
            )
        self.findings.append(
            {
                "id": finding_id,
                "rule": rule,
                "title": title,
                "component": component,
                "severity": severity,
                "original_severity": original,
                "suppressed": suppressed,
                "evidence": evidence,
                "reason": reason,
                "suggestion": suggestion,
                "confidence": confidence,
                "context_note": context_note,
            }
        )

    def result(self) -> dict[str, Any]:
        findings = sorted(
            self.findings, key=lambda f: (SEVERITY_ORDER.get(f["severity"], 5), f["rule"], f["id"])
        )
        by_severity: dict[str, int] = {}
        for finding in findings:
            by_severity[finding["severity"]] = by_severity.get(finding["severity"], 0) + 1
        actionable = [f for f in findings if not f["suppressed"]]
        highest = min(
            (SEVERITY_ORDER.get(f["severity"], 5) for f in actionable), default=5
        )
        return {
            "schema_version": "2.0",
            "inventory": {
                "name": self.inv.get("name"),
                "kind": self.inv.get("kind"),
                "sections": len(self.inv.get("sections") or []),
                "components": len(self.inv.get("components") or []),
            },
            "metrics": self.inv.get("metrics"),
            "context": {
                "product_type": self.context.product_type,
                "platform": self.context.platform,
                "intentional_deviations": self.context.deviations,
            },
            "findings": findings,
            "summary": {
                "total": len(findings),
                "actionable": len(actionable),
                "suppressed": len(findings) - len(actionable),
                "by_severity": by_severity,
                "highest": SEVERITY_LABEL.get(highest, "none"),
            },
            "limitations": self.limitations,
        }


# --------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------

def _evaluate(inv: dict[str, Any], context: ContextProfile) -> dict[str, Any]:
    report = _Report(inv, context)
    metrics = inv.get("metrics") or {}
    sections = inv.get("sections") or []
    components = inv.get("components") or []
    copy_text = " ".join(str(c) for c in inv.get("copy") or [])
    types = [s.get("type", "") for s in sections]
    type_counts: dict[str, int] = {}
    for name in types:
        type_counts[name] = type_counts.get(name, 0) + 1

    # AS-001 generic marketing composition
    required = {"hero", "features", "testimonials", "pricing", "faq", "logos"}
    present = {t for t in types if t in required}
    if len(present) >= 5:
        report.add(
            "AS-001",
            "Generic marketing page composition",
            component="page",
            severity="medium",
            evidence=f"{len(present)} of {len(required)} boilerplate sections present: {sorted(present)}",
            reason=(
                "The hero → features → logos → testimonials → pricing → FAQ sequence is used for "
                "unrelated products regardless of what the product actually needs to explain."
            ),
            suggestion=(
                "Derive section order from the buyer's decision path and the product's evidence. "
                "Remove sections that cannot be filled with real content."
            ),
            confidence="medium" if inv.get("kind") == "descriptor" else "low",
            suppressible_by=("generic-composition", "marketing-composition"),
        )

    # AS-002 repeated card grids
    card_like = sum(1 for t in types if "card" in t or "grid" in t)
    if card_like >= 3:
        report.add(
            "AS-002",
            "Repetitive card-based composition",
            component="page",
            severity="medium",
            evidence=f"{card_like} card/grid sections; {metrics.get('cards', 0)} card items",
            reason=(
                "Repeating the same card treatment for features, pricing, testimonials, and stats "
                "flattens hierarchy and makes unrelated content look interchangeable."
            ),
            suggestion=(
                "Choose the presentation per content type: tables for comparison, prose for narrative, "
                "lists for dense facts, and cards only where items are genuinely parallel."
            ),
            confidence="medium",
            suppressible_by=("card-composition", "repeated-cards"),
        )

    # AS-003 gradients
    gradients = int(metrics.get("gradients", 0) or 0)
    if gradients >= 2:
        report.add(
            "AS-003",
            "Unjustified gradient usage",
            component="visual-system",
            severity="medium" if gradients >= 6 else "low",
            evidence=f"{gradients} gradient declarations/detections",
            reason=(
                "Multiple gradients usually substitute for a colour system and can reduce contrast, "
                "increase visual noise, and make the product look like a template."
            ),
            suggestion=(
                "Keep a gradient only where it encodes brand, depth, or state. Otherwise use flat "
                "semantic colour roles and verify contrast over every stop."
            ),
            confidence="medium",
            suppressible_by=("gradients", "brand-gradient"),
        )

    # AS-004 glassmorphism
    glass = int(metrics.get("glass_panels", 0) or 0)
    if glass >= 2:
        report.add(
            "AS-004",
            "Glassmorphism without functional purpose",
            component="visual-system",
            severity="low",
            evidence=f"{glass} backdrop-filter/glass surfaces",
            reason=(
                "Translucent panels reduce text contrast and are frequently decorative, especially when "
                "nothing meaningful sits behind them."
            ),
            suggestion=(
                "Use glass only for transient overlays above real content, and provide an opaque fallback "
                "where backdrop-filter is unsupported."
            ),
            confidence="low",
            suppressible_by=("glass", "glassmorphism"),
        )

    # AS-005 typography
    tokens = inv.get("tokens") or {}
    typography = tokens.get("typography") or {}
    heading_font = str(typography.get("heading_font", "")).strip().lower()
    body_font = str(typography.get("body_font", "")).strip().lower()
    if heading_font and heading_font == body_font and self_brand_led(context):
        report.add(
            "AS-005",
            "Single generic typeface in a brand-led product",
            component="typography",
            severity="low",
            evidence=f"heading and body both use {heading_font!r}",
            reason=(
                "One default sans for every role gives no typographic voice in a context where "
                "identity is part of the product (portfolio, agency, editorial, commerce)."
            ),
            suggestion=(
                "Use weight, width, or a contrasting display face for hierarchy, or justify the neutral "
                "choice with a system/performance constraint."
            ),
            confidence="medium",
            suppressible_by=("neutral-typography", "performance-typography"),
        )

    # AS-006 pill overuse
    pills = int(metrics.get("pill_buttons", 0) or 0)
    total_buttons = sum(1 for c in components if c.get("type") == "button") or pills
    if pills >= 4 or (total_buttons and pills / total_buttons >= 0.6 and pills >= 2):
        report.add(
            "AS-006",
            "Pill-shaped controls used as a default",
            component="controls",
            severity="low",
            evidence=f"{pills} pill controls of {total_buttons} detected controls",
            reason=(
                "Pills read as tags or filters. Using them for primary actions blurs affordance and "
                "contributes to template-like sameness."
            ),
            suggestion=(
                "Reserve full-radius shapes for tags, chips, and toggles; give primary actions a shape "
                "that matches the system's hierarchy."
            ),
            confidence="medium",
            suppressible_by=("pill-controls",),
        )

    # AS-007 decoration
    decorative = int(metrics.get("decorative", 0) or 0)
    if decorative >= 2:
        report.add(
            "AS-007",
            "Decorative elements without a stated purpose",
            component="visual-system",
            severity="low",
            evidence=f"{decorative} blobs/glows/particles",
            reason=(
                "Ambient decoration competes with content, can hurt performance, and often hides a weak "
                "composition."
            ),
            suggestion=(
                "Remove decoration that does not communicate state, direct attention, or express brand; "
                "mark remaining decorative elements aria-hidden and non-interactive."
            ),
            confidence="low",
            suppressible_by=("decoration", "brand-decoration"),
        )

    # AS-008 testimonials
    testimonial_sections = [s for s in sections if "testimonial" in s.get("type", "")]
    for section in testimonial_sections:
        items = section.get("items")
        text = str(section.get("heading", "")) + " " + str(items if not isinstance(items, list) else " ".join(map(str, items)))
        if not ATTRIBUTION_HINT.search(text):
            report.add(
                "AS-008",
                "Testimonial without verifiable attribution",
                component=str(section.get("id")),
                severity="medium",
                evidence="Testimonial content has no name, role, company, or source.",
                reason="Unattributed quotes read as fabricated social proof and undermine trust.",
                suggestion="Use a real, attributable quote with permission, or remove the section.",
                confidence="medium",
            )
    if re.search(r"\b(trusted by|used by)\b", copy_text, re.I) and re.search(
        r"\b(thousands|millions|leading|top)\b", copy_text, re.I
    ) and not re.search(r"\b\d[\d,.]*\b", copy_text):
        report.add(
            "AS-008",
            "Unverifiable social-proof claim",
            component="copy",
            severity="low",
            evidence="Claims broad adoption without a number or named source.",
            reason="Vague authority claims are easy to make and hard to trust.",
            suggestion="Cite a specific, verifiable number or name the source; otherwise remove the claim.",
            confidence="medium",
        )

    # AS-009 arbitrary stats
    if "stat" in type_counts or re.search(r"\b\d{2,3}%", copy_text):
        stat_text = copy_text
        suspicious = [m.group(0) for m in SUSPICIOUS_STATS.finditer(stat_text)]
        has_source = bool(re.search(r"\b(source|according to|survey|report|measured|benchmark)\b", stat_text, re.I))
        if suspicious and not has_source:
            report.add(
                "AS-009",
                "Statistic without a source",
                component="copy",
                severity="medium",
                evidence=f"Numbers presented as facts without attribution: {', '.join(suspicious[:6])}",
                reason="Unsupported metrics presented as real business facts mislead users.",
                suggestion="Attribute each number to a real source and date, or remove it.",
                confidence="medium",
            )

    # AS-010 generic copy
    matches = []
    for pattern in GENERIC_COPY:
        matches.extend(m.group(0) for m in re.finditer(pattern, copy_text, re.I))
    if matches:
        report.add(
            "AS-010",
            "Generic marketing copy",
            component="copy",
            severity="low",
            evidence="Phrases: " + "; ".join(sorted(set(matches))[:6]),
            reason="Interchangeable claims do not tell the user what the product does or for whom.",
            suggestion="Replace with specific outcomes, constraints, and audience language.",
            confidence="high" if len(set(matches)) >= 2 else "medium",
            suppressible_by=("generic-copy",),
        )

    # AS-011 repetitive sections
    generic_types = {"", "section", "div", "main", "block", "container", "content", "wrapper"}
    repeated = {
        name: count
        for name, count in type_counts.items()
        if count >= 3 and name not in generic_types
    }
    if repeated:
        report.add(
            "AS-011",
            "Repeated section composition",
            component="page",
            severity="low",
            evidence="Repeated section types: " + ", ".join(f"{k}×{v}" for k, v in repeated.items()),
            reason="Repeating one layout for many section types reduces scanability and perceived effort.",
            suggestion="Vary structure by content type and alternate density.",
            confidence="medium",
        )

    # AS-012 motion
    animations = int(metrics.get("animations", 0) or 0)
    parallax = int(metrics.get("parallax", 0) or 0)
    cursor = int(metrics.get("cursor_effect", 0) or 0)
    if animations >= 6 or parallax or cursor:
        evidence = f"{animations} animation declarations"
        if parallax:
            evidence += f"; {parallax} parallax/scroll-hijack signals"
        if cursor:
            evidence += f"; {cursor} custom cursor effects"
        report.add(
            "AS-012",
            "Unmotivated or excessive motion",
            component="interaction",
            severity="medium" if (parallax or cursor) else "low",
            evidence=evidence,
            reason=(
                "Motion that does not communicate state adds cost, can trigger vestibular symptoms, "
                "and often accompanies scroll hijacking."
            ),
            suggestion=(
                "Keep transitions that explain change; remove entrance animations for their own sake; "
                "honour prefers-reduced-motion."
            ),
            confidence="medium",
            suppressible_by=("motion", "expressive-motion"),
        )
    if not metrics.get("has_reduced_motion", False) and animations:
        report.add(
            "AS-013",
            "Reduced-motion preference not handled",
            component="interaction",
            severity="medium",
            evidence="Animations present, no prefers-reduced-motion rule detected.",
            reason="Users who request reduced motion can still receive full animation.",
            suggestion="Add a reduced-motion path that removes non-essential movement.",
            confidence="medium",
        )

    # AS-014 hierarchy
    a11y = inv.get("a11y") or {}
    levels = a11y.get("heading_levels") or []
    h1_count = sum(1 for level in levels if level == 1)
    if h1_count > 1:
        report.add(
            "AS-014",
            "Multiple top-level headings",
            component="headings",
            severity="medium",
            evidence=f"{h1_count} h1 elements",
            reason="Competing primary headings weaken hierarchy and confuse assistive navigation.",
            suggestion="Use one h1 per page; express sub-sections with h2/h3 in order.",
            confidence="high",
        )
    for previous, current in zip(levels, levels[1:]):
        if current > previous + 1:
            report.add(
                "AS-014",
                "Skipped heading level",
                component="headings",
                severity="low",
                evidence=f"Heading level jumps from h{previous} to h{current}.",
                reason="Skipped levels break document outline navigation.",
                suggestion="Use sequential heading levels; style them independently of rank.",
                confidence="high",
            )
            break

    # AS-015 placeholders
    placeholder_hits = []
    for pattern in PLACEHOLDER_COPY:
        placeholder_hits.extend(m.group(0) for m in re.finditer(pattern, copy_text, re.I))
    if placeholder_hits:
        report.add(
            "AS-015",
            "Placeholder content shipped as real content",
            component="copy",
            severity="medium",
            evidence="Placeholder text: " + ", ".join(sorted(set(placeholder_hits))[:5]),
            reason="Placeholder copy signals an unfinished product and provides no user value.",
            suggestion="Replace with real content or clearly marked draft content.",
            confidence="high",
        )

    # AS-016 contrast
    colors = tokens.get("colors") or {}
    pairs = colors.get("contrast_pairs") or colors.get("pairs") or []
    for index, pair in enumerate(pairs):
        try:
            fg, bg = pair.get("foreground"), pair.get("background")
            if not fg or not bg:
                continue
            ratio = contrast_ratio(fg, bg)
        except (ValueError, AttributeError):
            report.add(
                "AS-016",
                "Colour pair could not be evaluated",
                component=f"contrast-pair-{index}",
                severity="low",
                evidence=f"Unparseable colours: {pair}",
                reason="Contrast cannot be verified, so a real barrier may exist.",
                suggestion="Provide standard hex or rgb values for text/background pairs.",
                confidence="high",
            )
            continue
        large = bool(pair.get("large_text"))
        threshold = 3.0 if large else 4.5
        if ratio < threshold:
            report.add(
                "AS-016",
                "Text contrast below WCAG AA",
                component=str(pair.get("name") or f"contrast-pair-{index}"),
                severity="critical" if ratio < 3.0 else "high",
                evidence=f"{fg} on {bg} = {ratio}:1 (needs {threshold}:1)",
                reason="Low contrast makes text unreadable for low-vision users and in bright environments.",
                suggestion="Raise contrast by changing the text or surface token, not by adding outlines.",
                confidence="high",
            )

    # AS-017 touch targets
    if context.platform == "mobile":
        targets = tokens.get("touch_targets") or []
        small = [t for t in targets if isinstance(t, dict) and float(t.get("size_px", 999)) < 44]
        if small:
            report.add(
                "AS-017",
                "Touch targets below platform minimum",
                component="controls",
                severity="high",
                evidence=f"{len(small)} targets under 44px: " + ", ".join(str(t.get("name", "?")) for t in small[:5]),
                reason="Small targets cause mis-taps and exclude users with motor impairments.",
                suggestion="Increase the interactive area to at least 44×44 CSS px without necessarily enlarging the visual.",
                confidence="high",
            )

    # AS-018 colour-only state
    states = tokens.get("state_signals") or []
    for state in states:
        if isinstance(state, dict) and state.get("color_only"):
            report.add(
                "AS-018",
                "State communicated by colour alone",
                component=str(state.get("name", "state")),
                severity="high",
                evidence=f"{state.get('name', 'state')} uses colour as its only signal.",
                reason="Colour-blind and monochrome-display users cannot perceive the state.",
                suggestion="Add text, icon, shape, or position in addition to colour.",
                confidence="high",
            )

    # AS-019 icon-only buttons without accessible name
    unlabeled_buttons = int(a11y.get("empty_buttons", 0) or 0)
    if unlabeled_buttons:
        report.add(
            "AS-019",
            "Controls without an accessible name",
            component="controls",
            severity="high",
            evidence=f"{unlabeled_buttons} buttons with no text, aria-label, or title.",
            reason="Screen-reader users hear only 'button' and cannot identify the action.",
            suggestion="Add a concise accessible name; hide purely decorative icons.",
            confidence="high",
        )

    # AS-020 token drift
    radii = tokens.get("radii") or []
    shadows = tokens.get("shadows") or []
    if isinstance(radii, list) and len({str(r) for r in radii}) > 4:
        report.add(
            "AS-020",
            "Radius scale has drifted",
            component="tokens",
            severity="low",
            evidence=f"{len(set(map(str, radii)))} distinct radii",
            reason="Many near-identical corner values create visual noise and maintenance cost.",
            suggestion="Collapse to a small semantic radius scale and map components onto it.",
            confidence="high",
        )
    if isinstance(shadows, list) and len({str(s) for s in shadows}) > 4:
        report.add(
            "AS-020",
            "Elevation scale has drifted",
            component="tokens",
            severity="low",
            evidence=f"{len(set(map(str, shadows)))} distinct shadows",
            reason="Inconsistent elevation weakens depth hierarchy.",
            suggestion="Define a small elevation scale tied to layering semantics.",
            confidence="high",
        )

    return report.result()


def self_brand_led(context: ContextProfile) -> bool:
    return context.product_type in {
        "portfolio",
        "agency",
        "creative",
        "editorial",
        "ecommerce",
        "commerce",
        "hospitality",
        "fashion",
        "media",
    }


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def analyze_descriptor(
    descriptor: dict[str, Any], context: dict[str, Any] | None = None
) -> dict[str, Any]:
    inv = descriptor_inventory(descriptor)
    merged_context = {**(descriptor.get("context") or {}), **(context or {})}
    ctx = ContextProfile(merged_context)
    if not inv.get("platform") and ctx.platform != "unknown":
        inv["platform"] = ctx.platform
    result = _evaluate(inv, ctx)
    result["source"] = {"kind": "descriptor", "name": inv["name"]}
    return result


def analyze_html(html: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
    inv = html_inventory(html)
    ctx = ContextProfile(context or {})
    if ctx.platform != "unknown":
        inv["platform"] = ctx.platform
    result = _evaluate(inv, ctx)
    result["source"] = {"kind": "html", "name": inv["name"]}
    a11y = inv.get("a11y") or {}
    additional: list[dict[str, Any]] = []
    if not a11y.get("lang"):
        additional.append(
            {
                "id": "AS-021:html",
                "rule": "AS-021",
                "title": "Document language missing",
                "component": "html",
                "severity": "high",
                "original_severity": "high",
                "suppressed": False,
                "evidence": "<html> has no lang attribute.",
                "reason": "Screen readers may use the wrong pronunciation rules.",
                "suggestion": "Set lang to the page's primary language.",
                "confidence": "high",
                "context_note": "",
            }
        )
    if not a11y.get("has_main"):
        additional.append(
            {
                "id": "AS-022:landmarks",
                "rule": "AS-022",
                "title": "No main landmark",
                "component": "landmarks",
                "severity": "low",
                "original_severity": "low",
                "suppressed": False,
                "evidence": "No <main> element detected.",
                "reason": "Assistive users rely on landmarks to skip repeated content.",
                "suggestion": "Wrap primary content in <main> and keep one per page.",
                "confidence": "high",
                "context_note": "",
            }
        )
    if a11y.get("images_missing_alt"):
        additional.append(
            {
                "id": "AS-023:images",
                "rule": "AS-023",
                "title": "Images without alt text",
                "component": "images",
                "severity": "medium",
                "original_severity": "medium",
                "suppressed": False,
                "evidence": f"{len(a11y['images_missing_alt'])} images lack alt; e.g. {a11y['images_missing_alt'][0][:80]}",
                "reason": "Meaningful images are invisible to screen readers; decorative ones are announced as noise.",
                "suggestion": "Add meaningful alt text, or alt=\"\" for purely decorative images.",
                "confidence": "high",
                "context_note": "",
            }
        )
    if a11y.get("unlabeled_inputs"):
        additional.append(
            {
                "id": "AS-024:forms",
                "rule": "AS-024",
                "title": "Form fields without labels",
                "component": "forms",
                "severity": "high",
                "original_severity": "high",
                "suppressed": False,
                "evidence": f"{len(a11y['unlabeled_inputs'])} inputs have no label, aria-label, or aria-labelledby.",
                "reason": "Unlabelled fields are ambiguous to screen-reader and voice-control users.",
                "suggestion": "Associate a visible <label> or provide an accessible name.",
                "confidence": "high",
                "context_note": "",
            }
        )
    if a11y.get("positive_tabindex"):
        additional.append(
            {
                "id": "AS-025:keyboard",
                "rule": "AS-025",
                "title": "Positive tabindex disrupts focus order",
                "component": "keyboard",
                "severity": "medium",
                "original_severity": "medium",
                "suppressed": False,
                "evidence": f"{a11y['positive_tabindex']} elements use positive tabindex.",
                "reason": "Positive values override DOM order and create unpredictable focus paths.",
                "suggestion": "Use tabindex=\"0\" or rely on native focus order.",
                "confidence": "high",
                "context_note": "",
            }
        )
    if a11y.get("videos_autoplay"):
        additional.append(
            {
                "id": "AS-026:media",
                "rule": "AS-026",
                "title": "Autoplaying media",
                "component": "media",
                "severity": "medium",
                "original_severity": "medium",
                "suppressed": False,
                "evidence": f"{a11y['videos_autoplay']} videos autoplay.",
                "reason": "Autoplay can disorient users and cannot always be paused.",
                "suggestion": "Require user initiation or provide visible pause controls and muted defaults.",
                "confidence": "high",
                "context_note": "",
            }
        )
    if additional:
        result["findings"].extend(additional)
        result["findings"].sort(
            key=lambda f: (SEVERITY_ORDER.get(f["severity"], 5), f["rule"], f["id"])
        )
        result["summary"]["total"] = len(result["findings"])
        result["summary"]["actionable"] = sum(1 for f in result["findings"] if not f["suppressed"])
        result["summary"]["suppressed"] = sum(1 for f in result["findings"] if f["suppressed"])
        result["summary"]["by_severity"] = {}
        for finding in result["findings"]:
            sev = finding["severity"]
            result["summary"]["by_severity"][sev] = result["summary"]["by_severity"].get(sev, 0) + 1
        highest = min(
            (SEVERITY_ORDER.get(f["severity"], 5) for f in result["findings"] if not f["suppressed"]),
            default=5,
        )
        result["summary"]["highest"] = SEVERITY_LABEL.get(highest, "none")
    return result


def analyze_source(text: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
    if re.search(r"<(?:html|body|div|section|main|header)\b", text, re.I):
        return analyze_html(text, context)
    descriptor = {
        "name": "Text content",
        "copy": [text],
        "sections": [],
        "components": [],
        "context": context or {},
    }
    return analyze_descriptor(descriptor, context)


def analyze_file(path: Path | str, context: dict[str, Any] | None = None) -> dict[str, Any]:
    path = Path(path)
    text = safe_read_text(path)
    if path.suffix.lower() in (".json",):
        import json

        data = json.loads(text)
        return analyze_descriptor(data, context)
    return analyze_source(text, context)


def merge_reports(reports: list[dict[str, Any]]) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    seen: set[str] = set()
    for report in reports:
        for finding in report.get("findings", []):
            key = f"{finding.get('rule')}:{finding.get('component')}"
            if key in seen:
                continue
            seen.add(key)
            findings.append(finding)
    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f["severity"], 5), f["rule"], f["id"]))
    by_severity: dict[str, int] = {}
    for finding in findings:
        by_severity[finding["severity"]] = by_severity.get(finding["severity"], 0) + 1
    highest = min(
        (SEVERITY_ORDER.get(f["severity"], 5) for f in findings if not f["suppressed"]),
        default=5,
    )
    return {
        "schema_version": "2.0",
        "findings": findings,
        "summary": {
            "total": len(findings),
            "actionable": sum(1 for f in findings if not f["suppressed"]),
            "suppressed": sum(1 for f in findings if f["suppressed"]),
            "by_severity": by_severity,
            "highest": SEVERITY_LABEL.get(highest, "none"),
        },
        "sources": [r.get("source") for r in reports],
    }
