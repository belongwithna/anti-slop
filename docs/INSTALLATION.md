# Installation

anti-slop has two parts: the skill package (Markdown instructions and resources) and
an optional Python toolkit. The skill works without installing anything if the
host agent can read files. The toolkit needs Python 3.10 or newer.

## Requirements

- Python 3.10+ for `../scripts/asdi.py` and the test suite.
- No mandatory third-party packages.
- Optional: PyYAML for broader YAML syntax; SQLite is part of the standard
  library and enables the optional search cache.

Check the environment:

```bash
python3 scripts/asdi.py doctor
```

`doctor` reports Python version, PyYAML availability, SQLite availability,
package paths, and that network access is not attempted by design.

## Install as an Agent Skill

Copy the whole directory into the skill location used by your host:

| Host | Typical location |
| --- | --- |
| Codex / OpenAI agents | `.agents/skills/anti-slop-design-intelligence/` |
| Claude Code | `.claude/skills/anti-slop-design-intelligence/` |
| OpenCode | a configured skills directory, or load `SKILL.md` explicitly |
| Gemini CLI | a configured extension/skill directory, or load `SKILL.md` |
| Other | any directory the agent can read; point it at `SKILL.md` |

Do not copy only `SKILL.md`. The references, knowledge base, schemas, and
scripts are part of the package.

## Use the toolkit without installing

Run from the package root:

```bash
python3 scripts/asdi.py --help
python3 scripts/asdi.py doctor
python3 scripts/asdi.py validate
```

Run from another directory:

```bash
python3 /path/to/anti-slop/scripts/asdi.py doctor
```

The CLI resolves the package root from its own location, so knowledge and
schemas are found regardless of the current directory.

## Optional: install as a module

From the package root:

```bash
python3 -m pip install -e .
```

An editable install is only useful if a `pyproject.toml` is present in your
distribution. The repository is intentionally runnable without packaging; the
launcher and `python3 -m asdi` from `../scripts/` are sufficient.

## Validate the installation

```bash
python3 scripts/asdi.py validate
python3 -m unittest discover -s tests -p 'test_*.py'
```

Expected result: validation passes and all tests pass. Validation checks
required files, frontmatter, internal links, JSON/YAML syntax, schemas,
knowledge entries and index, benchmark scenarios, CLI construction, adapter
capability notes, and embedded secrets.

## Uninstall

Delete the copied skill directory. If you created local knowledge, profiles,
reference collections, or research logs outside the package, delete those
separately; ASDI does not write outside roots you pass explicitly.
