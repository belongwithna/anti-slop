# Knowledge Base

The knowledge base is a directory of small, attributable JSON files. It works
offline, diffs cleanly in version control, and can be read by any agent that can
read files. The bundled collection seeds 40 entries across ten categories.

## Layout

```text
knowledge/
  principles/       5 entries
  typography/       4
  layout/           4
  color/            4
  interaction/      4
  accessibility/    5
  components/       4
  industries/       3
  platforms/        3
  patterns/         4
  index/index.json  generated catalogue; never hand-edit
  schema/           JSON schemas for entries and related artefacts
```

Each entry lives at `../knowledge/<category>/<id>.json`.

## Entry schema

Required fields:

| Field | Meaning |
| --- | --- |
| `id` | Lowercase slug, unique, 2–64 characters. |
| `title` | Human-readable title. |
| `category` | One of the ten categories. |
| `statement` | Transferable principle, at least 20 characters, no brand-specific copying. |
| `tags` | At least one lowercase slug tag. |
| `confidence` | `low`, `medium`, or `high` evidence quality. |
| `provenance` | `source_type` and `title`; optional URL, access date, licence, notes. |
| `status` | `active` or `deprecated`. |

Optional: `rationale`, `guidance`, `anti_patterns`, `applies_to`, `scope`,
`project`, `supersedes`, timestamps, and a generated `checksum`.

`scope` defaults to `universal`. A `project` scope requires a project slug and is
never imported into another project without explicit authorization.

Example:

```json
{
  "id": "contrast-minimums",
  "title": "Text contrast minimums",
  "category": "accessibility",
  "statement": "Body text needs at least 4.5:1 contrast against its background; large text needs at least 3:1.",
  "rationale": "Low-vision users and bright environments make marginal contrast unreadable.",
  "guidance": ["Check every state, not only the default.", "Verify text over images and gradients."],
  "anti_patterns": ["Light grey body text on white cards."],
  "applies_to": {"platforms": ["web", "mobile", "desktop"]},
  "tags": ["contrast", "wcag", "readability"],
  "confidence": "high",
  "provenance": {"source_type": "platform-guideline", "title": "WCAG 2.2 contrast minimum"},
  "scope": "universal",
  "status": "active"
}
```

## Operations

```bash
python3 scripts/asdi.py knowledge validate
python3 scripts/asdi.py knowledge stats
python3 scripts/asdi.py knowledge list
python3 scripts/asdi.py knowledge search contrast --limit 5
python3 scripts/asdi.py knowledge search --query "keyboard focus" --category accessibility
python3 scripts/asdi.py knowledge add --entry entry.json
python3 scripts/asdi.py knowledge update --id contrast-minimums --changes '{"confidence":"high"}'
python3 scripts/asdi.py knowledge remove --id contrast-minimums
python3 scripts/asdi.py knowledge index
```

Search is lexical and transparent: it matches text, tags, category, and
platform filters, then returns a score with the matched fields. It does not
pretend to be semantic search.

## Validation rules

- Required fields and types are checked against the schema.
- Categories must be one of the ten known categories.
- Tags must be lowercase slugs and unique.
- Statements shorter than 20 characters are rejected.
- Project-scoped entries must name a project.
- Secrets are rejected; embedded credentials are never stored.
- Duplicate detection compares title, statement, and tags. Near-duplicates
  require `--allow-duplicate`.

## Index

`../knowledge/index/index.json` stores counts, categories, and lightweight entry
summaries. Rebuild it after bulk edits:

```bash
python3 scripts/asdi.py knowledge index
```

The validator fails if the index count disagrees with the filesystem.

## Bundles

```bash
python3 scripts/asdi.py knowledge export --out bundle.json
python3 scripts/asdi.py knowledge export --out bundle.json --categories principles,accessibility
python3 scripts/asdi.py knowledge import --file bundle.json
```

Universal entries import directly. Project-scoped entries are skipped unless
`--authorize-reuse` is supplied; with `--project <slug>` the imported copies are
re-scoped to that project.

## Optional SQLite cache

SQLite is optional and rebuildable:

```bash
python3 scripts/asdi.py knowledge sqlite --db knowledge-index.sqlite
```

The cache uses FTS5 when available and falls back to `LIKE` queries. It never
replaces the JSON files.

## Adding knowledge safely

1. Prefer a principle over a style opinion.
2. State the context where it applies.
3. Record provenance; do not invent sources.
4. Mark confidence honestly.
5. Avoid proprietary copy, scraped assets, and client-confidential details.
6. Run `knowledge validate` and `knowledge index`.
