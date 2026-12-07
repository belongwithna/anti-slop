# Design DNA Profile Schema

Use this as a flexible analysis record. Unknown values should be `unknown`, `null`, or omitted; do not fabricate precision.

```yaml
design_dna:
  profile:
    name: "Descriptive direction name"
    source_refs:
      - "user-provided screenshot or URL"
    confidence: "low | medium | high"
    evidence_notes: []

  context:
    product_type: "unknown"
    platform: "web | mobile | desktop | multi-platform | unknown"
    audience: "unknown"
    primary_task: "unknown"

  identity:
    mood: []
    personality: []
    positioning: "unknown"

  typography:
    heading_role: "unknown"
    body_role: "unknown"
    hierarchy: "unknown"
    density: "unknown"
    exact_fonts: "unknown"

  color:
    background_roles: []
    surface_roles: []
    text_roles: []
    accent_roles: []
    estimated_values: []
    contrast_notes: []

  layout:
    composition: "unknown"
    grid: "unknown"
    density: "unknown"
    whitespace: "unknown"
    alignment: "unknown"

  imagery:
    art_direction: "unknown"
    crop: "unknown"
    texture: "unknown"
    iconography: "unknown"

  components:
    navigation: "unknown"
    actions: "unknown"
    forms: "unknown"
    data_display: "unknown"
    feedback: "unknown"

  interaction:
    observed_patterns: []
    inferred_patterns: []
    motion: "unknown"

  responsive:
    evidence: "unknown"
    observations: []

  principles_to_adapt: []
  elements_to_avoid: []
  accessibility_risks: []
  uncertainties: []
```

## Confidence guidance

- **High:** directly observable across adequate references or confirmed by source.
- **Medium:** supported by visible evidence but incomplete.
- **Low:** mostly inferred from partial or ambiguous material.

A confidence label describes evidence quality, not an objective probability.
