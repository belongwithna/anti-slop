# Testing

The test suite uses only `unittest` and the standard library. It exercises the
engines, CLI, schemas, fixtures, and package structure.

## Run

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```

Verbose:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Single module (run from `tests/` so the local `helpers` import resolves):

```bash
cd tests
python3 -m unittest test_antislop -v
```

From the package root you can also use the dotted module path with the test
directory on the path:

```bash
PYTHONPATH=tests python3 -m unittest tests.test_antislop -v
```

## What is covered

| Test module | Focus |
| --- | --- |
| `test_util.py` | YAML subset parsing/emission, safe joins, hashing, colour contrast, schema validation. |
| `test_security.py` | Injection and secret detection, redaction, path safety. |
| `test_knowledge.py` | Entry validation, add/update/remove, search, duplicates, index, bundles, project scoping. |
| `test_dna.py` | Blank and observation-based profiles, confidence, compare, merge strategies, adaptation, export. |
| `test_references.py` | Collection init, add file/URL/text, dedupe, review, verify, DNA links, path safety. |
| `test_antislop.py` | HTML and descriptor findings, suppression, clean fixtures, report shape, merge. |
| `test_benchmark.py` | Weights, critical gates, scoring, before/after comparison, distinctness, scenarios. |
| `test_tokens.py` | Token normalisation, validation, contrast checks, CSS/SCSS/Tailwind/Markdown exports. |
| `test_profiles.py` | Project profiles, decisions, references, DNA, privacy, import/export. |
| `test_workflows.py` | Registry completeness, selection cases, capability matrix, documentation coverage. |
| `test_research.py` | Research plans, sources, observations, principles, assessment, Markdown export. |
| `test_cli.py` | End-to-end CLI commands and exit codes. |
| `test_structural.py` | Required files, adapters, docs coverage, full package validation. |

Fixtures live in `tests/fixtures/` and include:

- `generic-landing.html` — deliberately generic marketing page.
- `clean-console.html` — operational console with no anti-slop findings.
- `descriptor-generic.json` and `descriptor-clean.json` — structured UI inventories.
- `design-system.json` — valid token specification.
- `evaluation-before.json`, `evaluation-after.json` — benchmark inputs.
- Reference, DNA, profile, and research fixtures used by their modules.

## Expected results

- All tests pass.
- `python3 scripts/asdi.py validate` passes.
- `python3 scripts/asdi.py doctor` reports no network access.
- Clean fixtures produce zero anti-slop findings.
- Generic fixtures produce the documented rule ids, including critical `AS-016`.
- Benchmark before-status is `blocked`; after-status is `verified`; comparison
  verdict is `improved`.

## Adding tests

1. Put reusable paths and loaders in `tests/helpers.py`.
2. Keep fixtures small and purpose-built.
3. Test behaviour and error paths, not implementation details.
4. For new rules, add both a positive and a clean/negative case.
5. For new CLI actions, assert exit code and parsed output.
6. Update `../docs/WORKFLOWS.md` when adding a workflow; a test checks coverage.
7. Update `../scripts/validate_skill.py` required files when adding mandatory docs.

## Static checks

There is no mandatory linter dependency. Useful local checks:

```bash
python3 -m compileall -q scripts tests
python3 scripts/asdi.py validate
```

## Limitations

Tests verify deterministic logic and file handling. They do not render HTML,
run a browser, measure real performance, or validate visual quality. Those
require host capabilities and are reported as untested when unavailable.
