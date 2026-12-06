# Architecture

anti-slop is an Agent Skill plus a small, deterministic Python toolkit. The skill
files tell a host agent how to reason and when to load references; the toolkit
makes the machine-checkable parts repeatable and testable.

## Design constraints

1. **Offline first.** No module performs network access. Research, URL
   inspection, vision, and rendering are host capabilities that must be
   supplied by the agent environment.
2. **Standard library only.** PyYAML and SQLite are optional enhancements. A
   built-in YAML subset parser keeps the package usable without PyYAML.
3. **Evidence over invention.** Every finding, score, and DNA field carries
   evidence or an explicit `unknown`/low-confidence label.
4. **Filesystem as source of truth.** Knowledge entries, profiles, references,
   and research logs are plain JSON/YAML. The SQLite index is a rebuildable
   cache.
5. **Safe by default.** All file operations reject path traversal, scans treat
   reference material as untrusted data, and persistent storage requires an
   explicit root supplied by the user.

## Layers

```text
SKILL.md                    host-facing instructions and workflow map
references/*.md             task-scoped reasoning guidance
docs/*.md                   operator and maintainer documentation
scripts/asdi/*.py           deterministic engines and CLI
knowledge/                  seeded design knowledge and JSON schemas
benchmarks/                 evaluation scenarios and fixtures
agents/                     per-host adapters and capability notes
tests/                      unittest suite and fixtures
```

## Python modules

| Module | Responsibility |
| --- | --- |
| `util.py` | YAML subset parser/emitter, atomic writes, hashing, slugs, safe joins, colour parsing and WCAG contrast maths. |
| `schema.py` | Small JSON Schema subset validator used by all schemas. |
| `security.py` | Prompt-injection and secret scanning, redaction, path validation. |
| `knowledge.py` | Filesystem knowledge base: add, update, remove, search, duplicate detection, index, bundles. |
| `knowledge_sqlite.py` | Optional SQLite FTS cache; never the source of truth. |
| `dna.py` | Design DNA construction from observations, confidence assessment, merge, compare, adapt, export. |
| `references.py` | Reference collections with attribution, permission, hashing, review status, DNA links. |
| `antislop.py` | Rule-based detection over structured descriptors, HTML, or source text. |
| `benchmark.py` | Weighted scoring, critical gates, before/after regression, distinctness. |
| `tokens.py` | Token normalisation, validation, and JSON/CSS/SCSS/Tailwind/Markdown exports. |
| `profiles.py` | Project memory: constraints, decisions, references, DNA, privacy, import/export. |
| `workflows.py` | Registry of six primary and eight specialised workflows; deterministic selection. |
| `research.py` | Optional research log: plan, sources, observations, principles, assessment. |
| `cli.py` | `asdi` command line surface and JSON/YAML output. |

`../scripts/asdi.py` is a thin launcher; `python3 -m asdi` works from `../scripts/`.

## Data flow

```text
user request
  -> workflow selection (workflows.py)
  -> input inspection (host capability)
  -> optional reference collection + DNA extraction (references.py, dna.py)
  -> creative direction + design/implementation (host agent, references/)
  -> anti-slop scan (antislop.py)
  -> benchmark evaluation and regression (benchmark.py)
  -> project memory update (profiles.py, knowledge.py)
```

The agent may enter at any point. Audits skip design steps; migrations start
from an existing system; research logs are optional.

## Determinism

- Selection scores, anti-slop findings, benchmark scores, merges, and exports
  are pure functions of their inputs.
- Timestamps are generated only when writing new records.
- JSON is emitted with sorted keys for stable diffs.
- Hashing uses canonical JSON so checksums are reproducible.

## Failure behaviour

Engines raise typed errors (`KnowledgeError`, `DnaError`, `ReferenceError`,
`DesignSystemError`, `BenchmarkError`, `ProfileError`) that the CLI converts to
exit code 1 with a message. Security findings use exit code 2 so scripts can
distinguish "clean" from "risky content". Missing optional capabilities never
produce fabricated output; they produce notes and limitations.

## Extension points

- Add knowledge categories only by updating `CATEGORIES`, the schema, and
  `REQUIRED_DIRS`.
- Add workflows in `WORKFLOWS`; selection and the capability matrix update
  automatically.
- Add anti-slop rules with a stable `AS-NNN` id and a suppression key.
- Add token exporters as pure functions returning text.
