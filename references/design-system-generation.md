# Design-System Generation

A design system is a set of semantic decisions with a small, stable surface. The
generator turns a JSON specification into tokens and documentation. It does not
invent a brand; the agent supplies roles and values from evidence.

## Specification

Required sections: `colors` and `typography`. Everything else is optional.

```json
{
  "name": "Acme Ops",
  "colors": {
    "brand": {"primary": "#0f766e", "on-primary": "#ffffff"},
    "neutral": {
      "background": "#ffffff",
      "surface": "#f5f5f4",
      "text": "#1c1917",
      "text-muted": "#57534e",
      "border": "#d6d3d1"
    },
    "focus": "#0f766e",
    "danger": "#b91c1c"
  },
  "typography": {
    "families": {"sans": "Inter, system-ui, sans-serif"},
    "scale": [
      {"name": "body", "size": "1rem", "line_height": "1.5", "weight": 400, "family": "sans"},
      {"name": "h1", "size": "2rem", "line_height": "1.15", "weight": 700, "family": "sans"}
    ]
  },
  "spacing": {"base": 4, "steps": [0, 1, 2, 3, 4, 6, 8, 12, 16, 24]},
  "radius": {"sm": "4px", "md": "8px", "lg": "12px"},
  "borders": {"width": {"hairline": "1px"}, "style": "solid"},
  "shadows": {"sm": "0 1px 2px rgb(0 0 0 / 0.06)"},
  "motion": {
    "duration": {"fast": "120ms", "normal": "200ms"},
    "easing": {"standard": "cubic-bezier(0.2, 0, 0, 1)"},
    "reduced_motion": true
  },
  "breakpoints": {"sm": "640px", "md": "768px", "lg": "1024px"},
  "components": {
    "button": {
      "variants": ["primary", "secondary", "ghost", "danger"],
      "states": ["default", "hover", "focus-visible", "active", "disabled", "loading"]
    }
  },
  "accessibility": {
    "requirements": ["Text contrast at least 4.5:1"],
    "contrast_pairs": [
      {"name": "muted on surface", "foreground": "neutral-text-muted", "background": "neutral-surface"}
    ]
  }
}
```

Nested colour groups flatten to names such as `neutral-text-muted` and
`brand-on-primary`. A token may reference another with `{color.neutral-text}` or
by name. Explicit contrast pairs and inferred `on-*` / `*-text-*` pairs are
checked.

## Validate

```bash
python3 scripts/asdi.py tokens validate --input design-system.json
```

Validation reports:

- Missing `colors` or `typography`
- Invalid CSS colour values
- Missing or non-pixel/rem type sizes
- Body styles without line height
- Palettes larger than 24 colours
- More than five radii or four shadows
- Non-monotonic or duplicate spacing
- Missing reduced-motion flag
- Contrast failures for resolvable pairs

Errors block generation; warnings require judgement.

## Generate

```bash
python3 scripts/asdi.py tokens build --input design-system.json --outdir dist
```

Outputs:

- `tokens.json` — normalised token tree
- `tokens.css` — CSS custom properties
- `_tokens.scss` — SCSS variables
- `tailwind.config.js` — Tailwind theme extension
- `DESIGN-SYSTEM.md` — usage documentation

Individual exports:

```bash
python3 scripts/asdi.py tokens css --input design-system.json
python3 scripts/asdi.py tokens scss --input design-system.json
python3 scripts/asdi.py tokens tailwind --input design-system.json
python3 scripts/asdi.py tokens markdown --input design-system.json
```

## Semantic roles first

Prefer roles over raw values:

- `background`, `surface`, `surface-raised`
- `text`, `text-muted`, `text-inverse`
- `border`, `border-strong`
- `accent`, `accent-hover`, `on-accent`
- `danger`, `warning`, `success`, `info`
- `focus`

Then map components to roles. A button should not hard-code `#0f766e`; it should
use `accent` and `on-accent`. This is what makes theme changes and dark mode
possible without a rewrite.

## Component contracts

For each component, document:

- Purpose and when to use it
- Variants and their hierarchy
- States: default, hover, focus-visible, active, disabled, loading, error,
  empty, read-only as relevant
- Sizes and density
- Accessibility requirements
- Responsive behaviour
- Content rules

Do not invent components the product does not need. A small system used
consistently beats a large catalogue of unused variants.

## Migration

1. Inventory existing hard-coded values.
2. Map each to a semantic role; list unmapped values.
3. Migrate incrementally, one component or surface at a time.
4. Run visual and accessibility checks after each step.
5. Document exceptions and deprecations.
6. Remove old values only after verification.

Do not force a lossy mapping. If a value has no semantic equivalent, add a role
or keep it as a documented exception.

## Quality checks

- Every colour role is used somewhere.
- Text/background pairs pass the required contrast.
- Focus is visible on every interactive element.
- Type scale is coherent and body text is readable.
- Spacing steps are monotonic and sufficient.
- Radius and elevation scales are small.
- Reduced motion is defined.
- Exports match the specification.
- Documentation explains when not to use a component.
