# Progress

Status of the ASDI modularisation. This file tracks what is implemented, what is
verified, and what remains.

## Current status

- Package version: 2.0.0
- Schema version: 2.0
- Knowledge entries: 40 across 10 categories
- Workflows: 6 primary + 8 specialised
- Anti-slop rules: AS-001–AS-026
- Benchmark scenarios: 10
- Test suite: 154 tests (see `docs/TESTING.md`)
- Network access: none by design
- Mandatory third-party dependencies: none

## Completed

### Audit

- Inventoried the original package: `SKILL.md`, README, licence, OpenAI
  adapter, eight references, and `validate_skill.py`.
- Preserved the original guidance and intent; expanded rather than replaced.
- Backed up the pristine package before changes.

### Engines

- `util.py`: YAML subset parser/emitter, atomic writes, hashing, slugs, safe
  joins, colour parsing, WCAG contrast.
- `schema.py`: JSON Schema subset validation.
- `security.py`: prompt-injection and secret scanning, redaction, path safety.
- `knowledge.py`: filesystem knowledge base, search, duplicates, index, bundles.
- `knowledge_sqlite.py`: optional SQLite FTS cache.
- `dna.py`: observation-based DNA, confidence, compare, merge, adapt, export.
- `references.py`: collections, manifests, provenance, permissions, trust,
  review, DNA links.
- `antislop.py`: 26 rules over descriptors, HTML, and source text with
  context-gated suppression.
- `benchmark.py`: weighted scoring, critical gates, regression, distinctness.
- `tokens.py`: token validation and JSON/CSS/SCSS/Tailwind/Markdown exports.
- `profiles.py`: project memory, decisions, references, DNA, privacy, sharing.
- `workflows.py`: 14-workflow registry, deterministic selection, capability
  matrix.
- `research.py`: optional research plan, sources, observations, principles,
  assessment, export.
- `cli.py` and `scripts/asdi.py`: complete command surface.

### Data

- 40 seeded knowledge entries across all ten categories.
- JSON schemas for knowledge entries, Design DNA, project profiles, and
  reference manifests.
- Generated knowledge index.
- 10 benchmark scenarios.

### Documentation

- Rewritten `SKILL.md` as a concise operating guide.
- Updated `README.md`.
- Added `docs/` for architecture, installation, usage, workflows, knowledge,
  references, compatibility, testing, security, and changelog.
- Added references for the anti-slop engine, creative direction, design-system
  generation, security model, and capability matrix.
- Added adapters for Claude Code, Gemini CLI, OpenCode, and generic hosts.

### Validation and tests

- Rewrote `scripts/validate_skill.py` to validate the full package.
- Added a `unittest` suite covering engines, CLI, fixtures, and structure.
- Fixed severity ordering, YAML timestamps, reference path resolution, token
  contrast pairing, CLI path errors, workflow selection scoring, and anti-slop
  false positives.

## Verification

Run:

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/asdi.py validate
python3 scripts/asdi.py doctor
```

Expected: all tests pass; validation passes; doctor reports no network access.

## Remaining work

These are deliberate follow-ups, not hidden gaps:

- Add more seeded knowledge entries only with attributable sources.
- Expand anti-slop rules for platform-specific patterns where evidence is
  reliable.
- Add optional renderer/browser integration when a host provides it; keep the
  static fallback.
- Add more benchmark scenarios for desktop and mobile-native products.
- Consider a `pyproject.toml` for packaging if distribution requires it.
- Add CI configuration for the host repository; the suite is CI-ready but no
  workflow file is shipped.
- Add visual regression comparison only as a host capability, never as a
  simulated feature.

## Known limitations

- Static inspection cannot judge rendered composition, motion, or interaction.
- DNA confidence reflects observation coverage, not objective truth.
- Benchmark scores depend on supplied evidence.
- Security scanning is advisory.
- The built-in YAML parser is a subset; PyYAML is optional.
- Research logs do not verify source liveness or reputation.

## Change log

See `docs/CHANGELOG.md`.
