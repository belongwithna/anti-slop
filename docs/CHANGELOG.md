# Changelog

All notable changes to the ASDI skill package. Versions follow the schema and
toolkit version; dates are ISO 8601.

## 2.0.0 — 2026-12-07

This release turns the instruction-only skill into a modular Design Intelligence
System while keeping the original guidance intact.

### Added

- `../scripts/asdi/` standard-library toolkit and `asdi` CLI.
- Filesystem knowledge base with ten categories, 40 seeded entries, schemas,
  generated index, search, duplicate detection, bundles, and optional SQLite
  cache.
- Design DNA engine: blank and observation-based profiles, coverage-based
  confidence, comparison, three merge strategies with conflict reporting,
  constraint adaptation, JSON/YAML export.
- Reference collections with manifest, attribution, licence, permission,
  hashing, duplicate detection, trust scanning, review status, and DNA links.
- Anti-slop engine with rules `AS-001`–`AS-026`, context-gated suppression,
  evidence, severity, confidence, and HTML/descriptor/source analysis.
- Benchmark system with weights 20/15/15/15/10/10/10/5, eight critical gates,
  before/after comparison, regression threshold, distinctness, and ten bundled
  scenarios.
- Design-system generator with JSON, CSS, SCSS, Tailwind, and Markdown exports.
- Project profiles with decisions, references, DNA, privacy flags, sharing
  review, import/export, and duplicate.
- Workflow registry: six primary and eight specialised workflows with
  deterministic selection and capability notes.
- Optional research workflow: plan, sources, observations, principles,
  assessment, Markdown export.
- Security scanning for prompt injection, secrets, hidden text, and unsafe
  paths.
- Agent adapters for OpenAI, Claude Code, Gemini CLI, OpenCode, and generic
  hosts.
- Full documentation set under `../docs/`.
- Expanded test suite covering engines, CLI, fixtures, and package structure.
- `PROGRESS.md` for implementation status and remaining work.

### Changed

- `SKILL.md` is now a concise operating guide with a workflow map and reference
  loading table; detailed procedures live in `../references/` and `../docs/`.
- `../scripts/validate_skill.py` validates the full package, not only file
  presence.
- `README.md` documents installation, the toolkit, capabilities, and
  limitations.
- `../agents/openai.yaml` describes the expanded capability set.

### Preserved

- Original anti-slop principles, capability honesty, reference ethics, and
  workflow guidance.
- Offline-first operation and no mandatory external services.
- Existing references and their intent, expanded rather than replaced.

## 1.0.0 — baseline

- Instruction-only Agent Skill with `SKILL.md`, eight references, OpenAI
  adapter metadata, licence, README, and a structural validator.
- Covered create, redesign, audit, improve, refactor, and design-system
  workflows; reference analysis; Design DNA schema; research protocol;
  validation rubric; platform adaptation; reference library.
