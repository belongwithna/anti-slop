# Anti-Slop Engine

The anti-slop engine is a rule-based diagnostic, not a taste judge. It inspects
structured evidence and reports patterns that commonly make interfaces generic,
unreadable, or harder to use. Every finding includes evidence, a reason, a
suggestion, severity, confidence, and suppression state.

## Inputs

1. **Structured descriptor** (JSON) — preferred, because the host agent can
   record what it actually observed.
2. **HTML** — static inspection of markup, headings, forms, media, and inline
   styles.
3. **Source text** — CSS/JS/component source; static pattern matching only.
4. **Context** — product type, platform, marketing flag, and documented
   deviations.

The engine never renders, screenshots, or interacts with a page. Reports always
include that limitation.

## Descriptor shape

```json
{
  "name": "Checkout",
  "platform": "web",
  "product_type": "commerce",
  "context": {"is_marketing": false},
  "sections": [
    {"id": "summary", "type": "summary", "heading": "Order summary"},
    {"id": "payment", "type": "form", "heading": "Payment"}
  ],
  "components": [
    {"id": "pay", "type": "button", "label": "Pay now", "props": {"pill": false}}
  ],
  "copy": ["Pay securely with a saved card."],
  "tokens": {
    "colors": {
      "contrast_pairs": [
        {"name": "body", "foreground": "#1c1917", "background": "#ffffff"}
      ]
    },
    "typography": {"heading_font": "Source Serif", "body_font": "Inter"},
    "radii": ["4px", "8px", "12px"],
    "shadows": ["0 1px 2px rgb(0 0 0 / .06)"],
    "touch_targets": [{"name": "pay", "size_px": 48}],
    "state_signals": [{"name": "error", "color_only": false}]
  },
  "a11y": {"heading_levels": [1, 2, 2], "empty_buttons": 0}
}
```

Unknown fields are omitted; absence is not evidence of a problem except where a
rule explicitly checks for a missing artefact.

## Rules

| Rule | Finding | Default severity | Suppression keys |
| --- | --- | --- | --- |
| `AS-001` | Generic marketing page composition | medium | `generic-composition`, `marketing-composition` |
| `AS-002` | Repetitive card-based composition | medium | `card-composition`, `repeated-cards` |
| `AS-003` | Unjustified gradient usage | low–medium | `gradients`, `brand-gradient` |
| `AS-004` | Glassmorphism without functional purpose | low | `glass`, `glassmorphism` |
| `AS-005` | Single generic typeface in a brand-led product | low | `neutral-typography`, `performance-typography` |
| `AS-006` | Pill-shaped controls used as a default | low | `pill-controls` |
| `AS-007` | Decorative elements without a stated purpose | low | `decoration`, `brand-decoration` |
| `AS-008` | Testimonial without verifiable attribution | medium | — |
| `AS-008` | Unverifiable social-proof claim | low | — |
| `AS-009` | Statistic without a source | medium | `generic-copy` |
| `AS-010` | Generic marketing copy | low | `generic-copy` |
| `AS-011` | Repeated section composition | low | — |
| `AS-012` | Unmotivated or excessive motion | low–medium | `motion`, `expressive-motion` |
| `AS-013` | Reduced-motion preference not handled | medium | — |
| `AS-014` | Multiple top-level headings | medium | — |
| `AS-014` | Skipped heading level | low | — |
| `AS-015` | Placeholder content shipped as real content | medium | — |
| `AS-016` | Colour pair could not be evaluated | low | — |
| `AS-016` | Text contrast below WCAG AA | high (critical below 3:1) | — |
| `AS-017` | Touch targets below platform minimum | high | — |
| `AS-018` | State communicated by colour alone | high | — |
| `AS-019` | Controls without an accessible name | high | — |
| `AS-020` | Radius scale has drifted | low | — |
| `AS-020` | Elevation scale has drifted | low | — |
| `AS-021` | Document language missing (HTML only) | high | — |
| `AS-022` | No main landmark (HTML only) | low | — |
| `AS-023` | Images without alt text (HTML only) | medium | — |
| `AS-024` | Form fields without labels (HTML only) | high | — |
| `AS-025` | Positive tabindex disrupts focus order (HTML only) | medium | — |
| `AS-026` | Autoplaying media (HTML only) | medium | — |

Critical findings are limited to contrast failures below 3:1. They are not
overridden by a high benchmark score.

## Context and suppression

A documented deviation moves a matching finding to `info` and records the
rationale. It does not delete the finding.

```json
{
  "product_type": "agency",
  "platform": "web",
  "is_marketing": true,
  "intentional_deviations": [
    {"pattern": "gradients", "rationale": "Registered brand gradient"},
    {"pattern": "generic-composition", "rationale": "Signed-off narrative order"}
  ]
}
```

Suppression is only valid when the rationale is specific and the pattern is
genuinely intentional. "The client likes it" is not a rationale for a
contrast failure, and critical accessibility rules have no suppression keys.

## Reading a report

- `summary.highest` — highest actionable severity.
- `summary.total` / `actionable` / `suppressed` — counts.
- `summary.by_severity` — distribution.
- `findings[]` — stable ids like `AS-016:body text`.
- `limitations[]` — what static inspection cannot know.

## Merge reports

`merge_reports` combines findings from multiple pages or states, deduplicates
by finding id, and records sources. Use it for multi-screen audits.

## What not to do

- Do not treat a low finding count as proof of quality.
- Do not suppress a finding without a documented, specific rationale.
- Do not use the engine to justify a style preference.
- Do not claim it tested rendering, interaction, or real accessibility.
- Do not average away critical gates in the benchmark.
