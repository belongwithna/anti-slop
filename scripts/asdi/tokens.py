"""Design-system token generation and export.

Input is a JSON/YAML specification. Output includes normalised semantic tokens,
accessibility checks, and exports to CSS custom properties, SCSS variables,
Tailwind-compatible configuration, JSON, and Markdown documentation.

Only tokens present in the specification are emitted. The generator never
invents a palette or type scale to look complete.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from .util import contrast_ratio, dump_data, parse_color

REQUIRED_SECTIONS = ("colors", "typography")


class DesignSystemError(ValueError):
    """Raised when a design-system specification is unusable."""


# --------------------------------------------------------------------------
# Normalisation
# --------------------------------------------------------------------------

def _flatten(prefix: str, value: Any, out: dict[str, Any]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            _flatten(f"{prefix}-{key}" if prefix else str(key), item, out)
    else:
        out[prefix] = value


def normalize(spec: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(spec, dict):
        raise DesignSystemError("specification must be an object")
    colors: dict[str, Any] = {}
    _flatten("", spec.get("colors") or {}, colors)

    typography = spec.get("typography") or {}
    families = typography.get("families") or {}
    if isinstance(families, dict):
        families = {name: (value.get("stack") if isinstance(value, dict) else value) for name, value in families.items()}
    scale = []
    for index, item in enumerate(typography.get("scale") or []):
        if not isinstance(item, dict) or not item.get("name") or not item.get("size"):
            raise DesignSystemError(f"typography.scale[{index}] needs a name and a size")
        scale.append(
            {
                "name": str(item["name"]),
                "size": str(item["size"]),
                "line_height": str(item.get("line_height", item.get("lineHeight", "")) or ""),
                "weight": item.get("weight"),
                "family": item.get("family"),
                "letter_spacing": item.get("letter_spacing"),
            }
        )

    spacing_spec = spec.get("spacing") or {}
    spacing: dict[str, Any] = {}
    if isinstance(spacing_spec, dict) and "steps" in spacing_spec:
        base = spacing_spec.get("base", 4)
        for step in spacing_spec["steps"]:
            spacing[str(step)] = f"{round(float(step) * float(base), 4):g}px"
    elif isinstance(spacing_spec, dict):
        _flatten("", spacing_spec, spacing)

    radius = {}
    _flatten("", spec.get("radius") or {}, radius)
    borders = spec.get("borders") or {}
    shadows = {}
    _flatten("", spec.get("shadows") or {}, shadows)
    motion = spec.get("motion") or {}
    durations = motion.get("duration") or {}
    easings = motion.get("easing") or {}
    breakpoints = spec.get("breakpoints") or {}

    return {
        "name": spec.get("name") or "design-system",
        "colors": colors,
        "typography": {"families": families, "scale": scale},
        "spacing": spacing,
        "radius": radius,
        "borders": borders,
        "shadows": shadows,
        "motion": {
            "duration": durations,
            "easing": easings,
            "reduced_motion": bool(motion.get("reduced_motion", False)),
        },
        "breakpoints": breakpoints,
        "components": spec.get("components") or {},
        "accessibility": spec.get("accessibility") or {},
    }


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------

def _resolve_color(value: str, colors: dict[str, Any]) -> str:
    text = str(value).strip()
    if text.startswith("{") and text.endswith("}"):
        text = text[1:-1]
        if text.startswith("color."):
            text = text[len("color."):]
    if text in colors:
        return str(colors[text])
    return text


def validate(spec: dict[str, Any]) -> dict[str, Any]:
    """Return {errors, warnings, checks} for a specification."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: list[dict[str, Any]] = []
    for section in REQUIRED_SECTIONS:
        if not spec.get(section):
            errors.append(f"missing required section: {section}")
    try:
        normalized = normalize(spec)
    except DesignSystemError as exc:
        return {"errors": [str(exc)], "warnings": [], "checks": [], "normalized": None}

    for name, value in normalized["colors"].items():
        try:
            parse_color(str(value))
        except ValueError:
            errors.append(f"color {name!r} is not a valid CSS colour: {value!r}")

    if not normalized["typography"]["scale"]:
        errors.append("typography.scale must define at least one text style")
    for style in normalized["typography"]["scale"]:
        match = re.fullmatch(r"([\d.]+)(px|rem|em)", style["size"])
        if not match:
            warnings.append(f"text style {style['name']!r} uses a non-pixel/rem size: {style['size']}")
            continue
        size = float(match.group(1))
        px = size * 16 if match.group(2) in ("rem", "em") else size
        if px < 12:
            warnings.append(f"text style {style['name']!r} is below 12px ({px:g}px); verify readability")
        if style["name"] in ("body", "base") and not style["line_height"]:
            warnings.append("body text style has no line_height")

    color_keys = set(normalized["colors"])
    if "focus" not in " ".join(color_keys).lower():
        warnings.append("no focus colour token found; keyboard focus visibility must still be specified")
    if len(color_keys) > 24:
        warnings.append(f"{len(color_keys)} colour tokens is a large palette; confirm each role is used")
    if len(normalized["radius"]) > 5:
        warnings.append(f"{len(normalized['radius'])} radius tokens; consider collapsing near-duplicates")
    if len(normalized["shadows"]) > 4:
        warnings.append(f"{len(normalized['shadows'])} shadow tokens; consider a smaller elevation scale")
    if not normalized["motion"]["reduced_motion"]:
        warnings.append("motion.reduced_motion is not set; reduced-motion behaviour must be defined")

    steps = []
    for key, value in normalized["spacing"].items():
        match = re.fullmatch(r"([\d.]+)px", str(value))
        if match:
            steps.append(float(match.group(1)))
    if steps and steps != sorted(steps):
        warnings.append("spacing steps are not monotonically increasing")
    if len(steps) != len(set(steps)):
        warnings.append("spacing scale contains duplicate values")

    # Contrast checks: explicit pairs plus inferred on-* pairs.
    pairs = list((spec.get("accessibility") or {}).get("contrast_pairs") or [])
    explicit = {
        (str(p.get("foreground")), str(p.get("background")))
        for p in pairs
        if isinstance(p, dict)
    }
    for key in color_keys:
        if key.startswith("on-") or "-on-" in key:
            match = re.match(r"^(?:(.*)-)?on-(.+)$", key)
            if match:
                prefix, role = match.group(1), match.group(2)
                base = f"{prefix}-{role}" if prefix else role
                if base in color_keys and (key, base) not in explicit:
                    pairs.append(
                        {
                            "name": f"{key} on {base}",
                            "foreground": key,
                            "background": base,
                            "large_text": False,
                        }
                    )
        parts = key.split("-")
        if "text" in parts:
            index = parts.index("text")
            prefix = "-".join(parts[:index])
            background = f"{prefix}-background" if prefix else "background"
            if background in color_keys and (key, background) not in explicit:
                pairs.append(
                    {
                        "name": f"{key} on {background}",
                        "foreground": key,
                        "background": background,
                        "large_text": False,
                    }
                )
    if "text" in color_keys and "background" in color_keys:
        pairs.append(
            {
                "name": "text on background",
                "foreground": "text",
                "background": "background",
                "large_text": False,
            }
        )
    for index, pair in enumerate(pairs):
        if not isinstance(pair, dict):
            errors.append(f"contrast_pairs[{index}] is not an object")
            continue
        fg = _resolve_color(str(pair.get("foreground", "")), normalized["colors"])
        bg = _resolve_color(str(pair.get("background", "")), normalized["colors"])
        large = bool(pair.get("large_text"))
        try:
            ratio = contrast_ratio(fg, bg)
        except ValueError as exc:
            errors.append(f"contrast pair {pair.get('name') or index}: {exc}")
            continue
        threshold = 3.0 if large else 4.5
        passed = ratio >= threshold
        checks.append(
            {
                "name": pair.get("name") or f"pair-{index}",
                "foreground": fg,
                "background": bg,
                "ratio": ratio,
                "threshold": threshold,
                "large_text": large,
                "pass": passed,
            }
        )
        if not passed:
            errors.append(
                f"contrast {pair.get('name') or index}: {ratio}:1 is below {threshold}:1 "
                f"({fg} on {bg})"
            )
    return {"errors": errors, "warnings": warnings, "checks": checks, "normalized": normalized}


# --------------------------------------------------------------------------
# Token emission
# --------------------------------------------------------------------------

def build(spec: dict[str, Any]) -> dict[str, Any]:
    report = validate(spec)
    if report["normalized"] is None:
        raise DesignSystemError("; ".join(report["errors"]))
    normalized = report["normalized"]
    tokens: dict[str, Any] = {"color": {}, "font": {}, "text": {}, "space": {}, "radius": {}, "shadow": {}, "duration": {}, "ease": {}, "border": {}}
    for name, value in normalized["colors"].items():
        tokens["color"][name] = str(value)
    for name, value in normalized["typography"]["families"].items():
        tokens["font"][name] = str(value)
    for style in normalized["typography"]["scale"]:
        entry = {"size": style["size"]}
        if style["line_height"]:
            entry["line-height"] = style["line_height"]
        if style["weight"] is not None:
            entry["weight"] = style["weight"]
        if style["family"]:
            entry["family"] = style["family"]
        if style["letter_spacing"]:
            entry["letter-spacing"] = style["letter_spacing"]
        tokens["text"][style["name"]] = entry
    tokens["space"] = normalized["spacing"]
    tokens["radius"] = normalized["radius"]
    tokens["shadow"] = normalized["shadows"]
    for name, value in (normalized["borders"].get("width") or {}).items():
        tokens["border"][f"width-{name}"] = value
    if normalized["borders"].get("style"):
        tokens["border"]["style"] = normalized["borders"]["style"]
    tokens["duration"] = normalized["motion"]["duration"]
    tokens["ease"] = normalized["motion"]["easing"]
    return {
        "schema_version": "2.0",
        "name": normalized["name"],
        "valid": not report["errors"],
        "errors": report["errors"],
        "warnings": report["warnings"],
        "contrast_checks": report["checks"],
        "tokens": tokens,
        "breakpoints": normalized["breakpoints"],
        "components": normalized["components"],
        "accessibility": normalized["accessibility"],
        "reduced_motion": normalized["motion"]["reduced_motion"],
    }


def _css_var(group: str, name: str) -> str:
    return f"--{group}-{str(name).replace('_', '-').replace('.', '-')}"


def export_css(built: dict[str, Any]) -> str:
    lines = [f"/* {built['name']} — generated by ASDI. Do not hand-edit generated values. */", ":root {"]
    for group in ("color", "font", "space", "radius", "shadow", "border", "duration", "ease"):
        values = built["tokens"].get(group) or {}
        if not values:
            continue
        lines.append(f"  /* {group} */")
        for name, value in values.items():
            if isinstance(value, dict):
                continue
            lines.append(f"  {_css_var(group, name)}: {value};")
    for name, entry in (built["tokens"].get("text") or {}).items():
        lines.append(f"  --text-{name}-size: {entry['size']};")
        if entry.get("line-height"):
            lines.append(f"  --text-{name}-line-height: {entry['line-height']};")
        if entry.get("weight") is not None:
            lines.append(f"  --text-{name}-weight: {entry['weight']};")
        if entry.get("family"):
            lines.append(f"  --text-{name}-family: var(--font-{entry['family']}, {entry['family']});")
        if entry.get("letter-spacing"):
            lines.append(f"  --text-{name}-letter-spacing: {entry['letter-spacing']};")
    lines.append("}")
    if built.get("reduced_motion"):
        lines.extend(
            [
                "",
                "@media (prefers-reduced-motion: reduce) {",
                "  :root {",
            ]
        )
        for name in (built["tokens"].get("duration") or {}):
            lines.append(f"    --duration-{name}: 0ms;")
        lines.extend(["  }", "}"])
    lines.extend(
        [
            "",
            "/* Breakpoints cannot be expressed as CSS variables; they are documented in tokens.json. */",
        ]
    )
    return "\n".join(lines) + "\n"


def export_scss(built: dict[str, Any]) -> str:
    lines = [f"// {built['name']} — generated by ASDI."]
    for group in ("color", "font", "space", "radius", "shadow", "border", "duration", "ease"):
        values = built["tokens"].get(group) or {}
        for name, value in values.items():
            if isinstance(value, dict):
                continue
            lines.append(f"${group}-{name}: {value};")
    for name, entry in (built["tokens"].get("text") or {}).items():
        lines.append(f"$text-{name}-size: {entry['size']};")
        if entry.get("line-height"):
            lines.append(f"$text-{name}-line-height: {entry['line-height']};")
    return "\n".join(lines) + "\n"


def export_tailwind(built: dict[str, Any]) -> str:
    tokens = built["tokens"]
    colors = dict(tokens.get("color") or {})
    spacing = dict(tokens.get("space") or {})
    font_family = {name: [value] for name, value in (tokens.get("font") or {}).items()}
    font_size = {}
    for name, entry in (tokens.get("text") or {}).items():
        if entry.get("line-height"):
            font_size[name] = [entry["size"], {"lineHeight": entry["line-height"]}]
        else:
            font_size[name] = entry["size"]
    theme = {
        "colors": colors,
        "spacing": spacing,
        "borderRadius": tokens.get("radius") or {},
        "boxShadow": tokens.get("shadow") or {},
        "fontFamily": font_family,
        "fontSize": font_size,
        "transitionDuration": tokens.get("duration") or {},
        "transitionTimingFunction": tokens.get("ease") or {},
    }
    if built.get("breakpoints"):
        theme["screens"] = built["breakpoints"]
    body = json.dumps(theme, indent=2).replace("\n", "\n    ")
    return (
        "// Generated by ASDI. Tailwind v3 configuration shape; v4 uses CSS-first @theme.\n"
        "module.exports = {\n"
        "  theme: {\n"
        "    extend: "
        + body
        + "\n  }\n};\n"
    )


def export_markdown(built: dict[str, Any]) -> str:
    tokens = built["tokens"]
    lines = [
        f"# {built['name']} design tokens",
        "",
        f"Generated by ASDI. Status: **{'valid' if built['valid'] else 'has errors'}**.",
        "",
        "## Colour",
        "",
        "| Token | Value |",
        "|---|---|",
    ]
    for name, value in (tokens.get("color") or {}).items():
        lines.append(f"| `color-{name}` | `{value}` |")
    lines.extend(["", "## Typography", "", "| Role | Size | Line height | Weight | Family |", "|---|---|---|---|---|"])
    for name, entry in (tokens.get("text") or {}).items():
        lines.append(
            f"| `{name}` | {entry['size']} | {entry.get('line-height', '—')} | "
            f"{entry.get('weight', '—')} | {entry.get('family', '—')} |"
        )
    if tokens.get("font"):
        lines.extend(["", "### Families", ""])
        for name, value in tokens["font"].items():
            lines.append(f"- `{name}`: {value}")
    for group, label in (("space", "Spacing"), ("radius", "Radius"), ("shadow", "Elevation"), ("duration", "Motion duration"), ("ease", "Motion easing")):
        values = tokens.get(group) or {}
        if not values:
            continue
        lines.extend(["", f"## {label}", "", "| Token | Value |", "|---|---|"])
        for name, value in values.items():
            lines.append(f"| `{group}-{name}` | `{value}` |")
    if built.get("contrast_checks"):
        lines.extend(["", "## Contrast checks", "", "| Pair | Ratio | Required | Result |", "|---|---:|---:|---|"])
        for check in built["contrast_checks"]:
            lines.append(
                f"| {check['name']} | {check['ratio']}:1 | {check['threshold']}:1 | "
                f"{'pass' if check['pass'] else 'FAIL'} |"
            )
    if built.get("components"):
        lines.extend(["", "## Components", "", "```json", json.dumps(built["components"], indent=2), "```"])
    requirements = (built.get("accessibility") or {}).get("requirements") or []
    lines.extend(["", "## Accessibility requirements", ""])
    if requirements:
        lines.extend(f"- {item}" for item in requirements)
    else:
        lines.append(
            "- Verify text contrast (4.5:1 normal, 3:1 large), visible focus, accessible names, "
            "keyboard operation, and reduced-motion behaviour."
        )
    if built.get("warnings"):
        lines.extend(["", "## Warnings", ""] + [f"- {warning}" for warning in built["warnings"]])
    if built.get("errors"):
        lines.extend(["", "## Errors", ""] + [f"- {error}" for error in built["errors"]])
    return "\n".join(lines) + "\n"


def write_bundle(spec: dict[str, Any], outdir: Path | str) -> dict[str, Any]:
    built = build(spec)
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    written = {}
    written["tokens.json"] = str(dump_data(outdir / "tokens.json", built, "json"))
    (outdir / "tokens.css").write_text(export_css(built), encoding="utf-8")
    written["tokens.css"] = str(outdir / "tokens.css")
    (outdir / "tokens.scss").write_text(export_scss(built), encoding="utf-8")
    written["tokens.scss"] = str(outdir / "tokens.scss")
    (outdir / "tailwind.config.js").write_text(export_tailwind(built), encoding="utf-8")
    written["tailwind.config.js"] = str(outdir / "tailwind.config.js")
    (outdir / "TOKENS.md").write_text(export_markdown(built), encoding="utf-8")
    written["TOKENS.md"] = str(outdir / "TOKENS.md")
    return {"built": built, "files": written}
