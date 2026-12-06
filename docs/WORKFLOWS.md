# Workflows

anti-slop defines six primary workflows and eight specialised workflows. Selection is
deterministic: trigger phrases score by phrase length, workflows have a small
priority bonus, and explicit hyphenated workflow ids receive an extra bonus. The
agent may combine workflows when a request genuinely spans several.

```bash
python3 scripts/asdi.py workflow list
python3 scripts/asdi.py workflow list --primary-only
python3 scripts/asdi.py workflow show --id redesign
python3 scripts/asdi.py workflow select --request "Audit this page for accessibility"
python3 scripts/asdi.py workflow capabilities
```

## Primary workflows

| Id | Name | Use when |
| --- | --- | --- |
| `create` | Create | Designing a new interface, screen, or product experience. |
| `redesign` | Redesign | Replacing a generic, outdated, or inconsistent visual direction while preserving function. |
| `audit` | Audit | Reviewing an existing interface and reporting evidence-based issues. |
| `improve` | Improve | Making targeted changes without changing the established identity. |
| `refactor` | Refactor | Improving implementation quality without changing intended appearance or behaviour. |
| `design-system` | Design system | Defining or evolving tokens, typography, components, states, and usage rules. |

### `create`

Required inputs: product purpose, primary user task, platform. Optional:
audience, brand constraints, references, existing stack, content.

1. Establish context.
2. Inspect provided references and assets.
3. Define a creative direction with rationale.
4. Design information architecture and responsive composition.
5. Define only the tokens and components the product needs.
6. Implement if requested.
7. Validate against the brief, anti-slop rules, and critical gates.

Output: creative direction, layout and interaction decisions, design-system
decisions, risks and assumptions.

### `redesign`

Required: current interface or description, reason for redesign. Optional:
brand constraints, references, analytics or feedback, stack.

1. Inspect the current UI and record what works.
2. Separate structural, visual, content, and interaction problems.
3. Identify generic patterns with the anti-slop engine.
4. Extract reference DNA; resolve conflicts explicitly.
5. Propose a coherent replacement direction.
6. Implement incrementally in the existing stack.
7. Compare before and after; detect regressions.

Output: diagnosis, new direction, implementation changes, before/after
comparison.

### `audit`

Required: interface evidence (code, screenshot, or description). Optional:
audience, platform, accessibility level, benchmark history.

1. Inspect available states and sizes.
2. Record observations with evidence and confidence.
3. Run the anti-slop engine where structured evidence exists.
4. Separate critical failures from aesthetic preferences.
5. Prioritise by severity and user impact.
6. Recommend specific fixes and verification steps.

Output: prioritised findings, evidence and severity, recommended fixes,
limitations.

### `improve`

Required: target component or experience, current implementation or
description. Optional: specific complaint, success metric, constraints.

1. Locate the exact component or flow.
2. State what must not change.
3. Make the smallest coherent set of changes.
4. Verify adjacent states and responsive behaviour.
5. Report what changed and what was intentionally left alone.

Output: focused changes, preserved-identity notes, verification results.

### `refactor`

Required: existing source code. Optional: tests, style guide, performance
concerns.

1. Read the implementation and record observable behaviour.
2. Identify duplication, fragile selectors, inconsistent tokens, and
   accessibility defects.
3. Refactor incrementally, preserving appearance unless change is requested.
4. Run available lint, type, build, and test commands.
5. Compare behaviour before and after.

Output: refactoring plan, code changes, checks run, behaviour comparison.

### `design-system`

Required: product context, existing UI or brand constraints. Optional: current
tokens, component inventory, platform targets, accessibility level.

1. Inventory existing patterns and inconsistencies.
2. Define semantic roles before raw values.
3. Generate only needed token groups; validate contrast and scale.
4. Specify component variants, states, and responsive rules.
5. Export tokens and usage documentation.
6. Document migration steps.

Output: token specification, exports (JSON/CSS/SCSS/Tailwind), component
contracts, documentation.

## Specialised workflows

| Id | Name | Use when |
| --- | --- | --- |
| `reference-analysis` | Reference analysis | Analysing screenshots, images, moodboards, URLs, or descriptions. |
| `design-dna-extraction` | Design DNA extraction | Turning observations into a structured, confidence-labelled profile. |
| `multi-reference-fusion` | Multi-reference fusion | Merging several references into one direction with explicit conflicts. |
| `design-comparison` | Design comparison | Comparing designs or profiles and detecting regressions. |
| `accessibility-audit` | Accessibility audit | Evidence-based accessibility review with remediation. |
| `responsive-audit` | Responsive audit | Checking layout and interaction across viewports. |
| `design-research` | Design research | Optional, source-attributed research with browser/search tools. |
| `design-system-migration` | Design-system migration | Moving an existing interface onto a new token and component system. |

### `reference-analysis`

Required: reference material. Optional: target project context, aspects to
focus on.

1. Confirm which capabilities exist (vision, browser).
2. Analyse each reference independently.
3. Separate observed facts from interpretations; label confidence.
4. Record composition, typography, colour roles, imagery, components,
   interaction clues, risks.
5. Summarise transferable principles and unsuitable traits.

Output: per-reference observations, confidence labels, transferable principles,
risks.

### `design-dna-extraction`

Required: reference material or observations. Optional: target platform,
aspects to prioritise.

1. Collect observations with evidence type and source id.
2. Map observations to DNA fields; leave the rest `unknown`.
3. Assess coverage-based confidence.
4. Validate against the schema.
5. Export JSON or YAML and link it to the reference collection.

Output: DNA profile, confidence assessment, unknowns list.

### `multi-reference-fusion`

Required: two or more analysed references. Optional: priority order, exclusions,
brand constraints.

1. Validate each profile.
2. Merge with an explicit strategy: `primary`, `consensus`, or `strict`.
3. List conflicts with values and sources.
4. Resolve each conflict with a stated rationale; never average silently.
5. Add an original organising idea.

Output: merged profile, conflict list, resolution rationale, uncertainties.

### `design-comparison`

Required: two designs, profiles, or evaluations. Optional: weights, regression
threshold.

1. Normalise both inputs.
2. Diff dimensions and gates.
3. Distinguish improvement from change.
4. Flag regressions and new critical failures.
5. Report a verdict with evidence.

Output: diff, regression list, verdict.

### `accessibility-audit`

Required: source code, rendered screenshots, or interactive access. Optional:
target WCAG level, assistive technology, known issues.

1. Check semantics, names, roles, and landmarks.
2. Check contrast for declared colour pairs.
3. Check keyboard reachability and focus order where testable.
4. Check responsive and zoom behaviour where testable.
5. Separate automated checks from manual verification.
6. Report severity, evidence, and remediation.

Output: findings with WCAG references, verification status, remediation steps.

### `responsive-audit`

Required: source code or rendered views at multiple sizes. Optional: target
devices, viewport analytics.

1. Identify breakpoints and layout primitives.
2. Check reflow, overflow, tap targets, and navigation.
3. Check orientation, zoom, and long content where testable.
4. Distinguish mobile design from a shrunken desktop layout.
5. Report issues with viewport evidence.

Output: viewport findings, breakpoint recommendations, untested sizes.

### `design-research`

Required: research question, target context. Optional: source constraints,
recency requirement.

1. Translate the brief into focused queries.
2. Prefer primary sources and official guidelines.
3. Record title, URL, access date, observation, and confidence.
4. Separate facts from interpretation.
5. Evaluate transferability; reject trend-chasing.

Output: research log, transferable principles, rejected patterns, limitations.

### `design-system-migration`

Required: current implementation, target system or tokens. Optional: test
coverage, rollout constraints, visual regression tooling.

1. Inventory current values and map them to semantic target tokens.
2. Identify unmapped and conflicting values; do not force lossy mappings.
3. Migrate incrementally with visual checks.
4. Preserve behaviour and accessibility; watch contrast regressions.
5. Document deprecations and exceptions.

Output: mapping table, migration changes, exceptions, verification results.

## Capability notes

`workflow capabilities` reports which workflows require or benefit from
`vision`, `browser`, `filesystem`, `terminal`, and `image-generation`. Missing
capabilities produce explicit fallback notes rather than simulated work.
