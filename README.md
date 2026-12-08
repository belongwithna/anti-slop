# Anti-Slop

**Design with intention. Create beyond templates.**

Anti-Slop is an agent-agnostic design intelligence skill and local toolkit for creating, redesigning, auditing, improving, refactoring, and systematizing web, mobile, and desktop interfaces.

It helps AI agents move beyond generic, repetitive, and contextually inappropriate UI patterns through structured design knowledge, reference analysis, Design DNA, creative direction, and evidence-based validation.

Anti-Slop does not enforce one visual style or reject popular design patterns. It encourages intentional design decisions based on product context, usability, accessibility, and visual consistency.

## Overview

Anti-Slop combines a portable Agent Skill with a local Python toolkit.

The skill provides design instructions and reasoning workflows, while the toolkit provides deterministic operations for knowledge management, reference handling, design analysis, benchmarking, and design-system generation.

**Core principle: Every significant design decision should have a reason.**

## Features

### Design Intelligence
- Context-aware design direction.
- Product and platform-specific considerations.
- Intentional visual hierarchy and composition.
- Guidance for usability, accessibility, and consistency.

### Reference Intelligence
- Screenshot and image analysis guidance.
- URL-based reference workflows when browser access is available.
- Text and moodboard analysis.
- Reference collections and manifests.
- Provenance, permissions, hashes, review status, and Design DNA links.

### Design DNA
- Observation-based design profiles.
- Confidence-labelled characteristics.
- Reference comparison.
- DNA merging and conflict handling.
- Design DNA adaptation and export.

### Anti-Slop Engine
- 26 detection rules (`AS-001` to `AS-026`).
- Analysis of descriptors, HTML, and source text.
- Evidence-based findings.
- Context-gated suppression to reduce false positives.

### Benchmark Engine
- Weighted design evaluation.
- Eight critical failure gates.
- Regression detection.
- Design distinctness checks.
- Ten built-in benchmark scenarios.

### Design System Generator
Generate and validate design tokens with exports for:
- JSON
- CSS variables
- SCSS
- Tailwind-compatible configuration
- Markdown documentation

### Design Knowledge Base
- 40 seeded knowledge entries.
- 10 knowledge categories.
- Filesystem-based storage.
- Search and indexing.
- Duplicate detection.
- Structured schemas.
- Optional SQLite FTS cache.

### Project Profiles
- Project-specific design memory.
- Constraints and decisions.
- References and Design DNA.
- Privacy and sharing controls.

### Research Engine
- Research planning.
- Source and observation records.
- Design principle assessment.
- Source-attributed research exports.

Dynamic research depends on browser or search capabilities supplied by the host agent.

### Security
- Prompt-injection scanning.
- Secret detection and redaction.
- Path-safety checks.
- Reference permission handling.
- Privacy-aware project memory.

## Visual A/B Comparison

The following screenshots come from a small experiment using the same **Retro Pixel / Digital Nostalgia** portfolio brief.

Both versions were asked to build a portfolio for the same fictional developer, with the same content, color palette, page sections, technical stack, and functional requirements. The intended variable was whether the Anti-Slop skill was used.

### Without Anti-Slop

![Portfolio generated without Anti-Slop](docs/images/without.jpeg)

### With Anti-Slop

![Portfolio generated with Anti-Slop](docs/images/with.jpeg)

### What this comparison is intended to show

The experiment is intended to explore whether a structured design-intelligence workflow can influence:
- Visual hierarchy and page composition.
- Consistency between sections.
- Use of typography, spacing, and color.
- The relationship between the visual theme and interface usability.
- The amount and purpose of decorative detail.

**Interpretation note:** The screenshot attribution reflects the experiment's working labels. Visual appearance alone cannot prove that an agent successfully loaded or followed the skill. The results are illustrative examples, not a controlled benchmark or a claim that Anti-Slop always produces a better design.

For a fair comparison, keep the model, agent configuration, project brief, available assets, and testing conditions consistent. Record whether the skill was actually loaded and retain the agent's execution report.

**Interpretation note:** The screenshot attribution reflects the experiment's working labels. Visual appearance alone cannot prove that an agent successfully loaded or followed the skill. The results are illustrative examples, not a controlled benchmark or a claim that Anti-Slop always produces a better design.

For a fair comparison, keep the model, agent configuration, project brief, available assets, and testing conditions consistent. Record whether the skill was actually loaded and retain the agent's execution report.

## Workflows

Anti-Slop provides 14 workflows.

**Primary workflows**

| Workflow | Description |
|---|---|
| `create` | Create a new interface |
| `redesign` | Establish a new visual direction |
| `audit` | Audit an existing interface |
| `improve` | Improve an interface without unnecessarily changing its identity |
| `refactor` | Improve implementation quality |
| `design-system` | Generate and validate a design system |

**Specialized workflows**

- `reference-analysis`
- `design-dna-extraction`
- `multi-reference-fusion`
- `design-comparison`
- `accessibility-audit`
- `responsive-audit`
- `design-research`
- `design-system-migration`

## Architecture

```text
anti-slop/
├── SKILL.md
├── README.md
├── LICENSE
├── PROGRESS.md
├── agents/
├── references/
├── docs/
│   └── assets/
│       └── anti-slop-comparison/
│           ├── without-anti-slop.webp
│           └── with-anti-slop.webp
├── scripts/
│   ├── asdi.py
│   └── asdi/
├── knowledge/
│   ├── schema/
│   ├── principles/
│   ├── typography/
│   ├── layout/
│   ├── color/
│   ├── interaction/
│   ├── accessibility/
│   ├── components/
│   ├── industries/
│   ├── platforms/
│   ├── patterns/
│   └── index/
├── benchmarks/
└── tests/
    └── fixtures/
```

The filesystem is the source of truth. SQLite is an optional, rebuildable search cache.

## Installation

Anti-Slop can be used as a skill by compatible AI agents.

Copy the complete repository directory into the skill location supported by your agent.

| Agent | Typical location |
|---|---|
| Codex / OpenAI agents | `.agents/skills/anti-slop` |
| Claude Code | `.claude/skills/anti-slop` |
| OpenCode | Configured skills directory or explicit `SKILL.md` loading |
| Gemini CLI | Configured extension/skill directory or explicit `SKILL.md` loading |
| Other agents | Any location the agent can access |

Do not copy only `SKILL.md`. References, knowledge, schemas, scripts, and supporting resources are part of the package.

See [Installation Guide](docs/INSTALLATION.md).

## Requirements

- Python 3.10 or newer.
- No mandatory third-party Python dependencies.
- PyYAML is optional.
- SQLite is optional and uses the Python standard library.
- Network access is not required for built-in toolkit functionality.

## Quick Start

Run environment diagnostics:

```bash
python3 scripts/asdi.py doctor
```

Validate the package:

```bash
python3 scripts/asdi.py validate
```

Select a workflow:

```bash
python3 scripts/asdi.py workflow select \
  --request "Redesign this generic landing page"
```

Analyze an HTML file:

```bash
python3 scripts/asdi.py antislop \
  tests/fixtures/generic-landing.html \
  --format markdown
```

Evaluate a benchmark:

```bash
python3 scripts/asdi.py benchmark evaluate \
  --input tests/fixtures/evaluation-before.json
```

Search design knowledge:

```bash
python3 scripts/asdi.py knowledge search contrast
```

Generate design-system outputs:

```bash
python3 scripts/asdi.py tokens build \
  --input design-system.json \
  --outdir dist
```

## Usage Examples

Ask your AI agent:

**Create**
> Use Anti-Slop to create a distinctive desktop dashboard for a project management application.

**Redesign**
> Use Anti-Slop to redesign this interface. Preserve its functionality while developing a more intentional visual identity.

**Reference Analysis**
> Analyze these design references, extract their Design DNA, identify conflicts, and develop an original creative direction.

**Audit**
> Audit this landing page for generic design patterns, visual hierarchy problems, accessibility issues, and responsive inconsistencies.

**Design System**
> Use Anti-Slop to create a consistent design system with typography, color roles, spacing, components, and interaction states.

## Testing

Run the complete test suite:

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```

Run package validation:

```bash
python3 scripts/asdi.py validate
```

Run environment diagnostics:

```bash
python3 scripts/asdi.py doctor
```

The current v2.0.0 implementation includes 154 unit tests.

These tests cover toolkit functionality, CLI operations, fixtures, and package structure. They do not replace real-world visual testing or compatibility testing across different AI agents.

## Capabilities and Limitations

Anti-Slop is a skill and local toolkit, not a browser, vision model, image generator, design database, or frontend runtime.

It uses capabilities exposed by the host AI agent when available.

- URL inspection requires browser access.
- Dynamic research requires browser or search access.
- Screenshot interpretation requires vision capability.
- Rendered visual validation requires an available renderer or browser integration.
- Static analysis cannot fully evaluate rendered composition, motion, or real interaction.

Anti-Slop does not simulate unavailable capabilities or claim tests that were not performed.

## Project Status

**Current version: 2.0.0**

| Component | Current status |
|---|---:|
| Schema version | 2.0 |
| Knowledge entries | 40 |
| Knowledge categories | 10 |
| Workflows | 14 |
| Anti-slop rules | 26 |
| Benchmark scenarios | 10 |
| Unit tests | 154 |
| Mandatory third-party dependencies | 0 |
| Built-in network access | None |

See [PROGRESS.md](PROGRESS.md) and [CHANGELOG.md](docs/CHANGELOG.md) for implementation details and development history.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Installation](docs/INSTALLATION.md)
- [Usage](docs/USAGE.md)
- [Workflows](docs/WORKFLOWS.md)
- [Knowledge Base](docs/KNOWLEDGE-BASE.md)
- [Reference Management](docs/REFERENCE-MANAGEMENT.md)
- [Compatibility](docs/COMPATIBILITY.md)
- [Testing](docs/TESTING.md)
- [Security](docs/SECURITY.md)
- [Changelog](docs/CHANGELOG.md)
- [Progress](PROGRESS.md)

## Contributing

Contributions are welcome.

You can contribute by:
- Improving design knowledge and principles.
- Adding attributable knowledge entries.
- Expanding anti-slop detection rules.
- Adding benchmark scenarios.
- Improving agent compatibility.
- Reporting bugs and suggesting improvements.
- Improving documentation and test coverage.

Please include evidence and context when proposing new design rules or knowledge entries.

## License

MIT License. See [LICENSE](LICENSE).

---

**Anti-Slop**

*Less generic design. More intentional design.*
