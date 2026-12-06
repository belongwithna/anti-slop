# Compatibility

anti-slop is designed for Agent Skills hosts and for direct use from a terminal. It
does not require a specific model, framework, or cloud service.

## Host compatibility

| Host | Support | Notes |
| --- | --- | --- |
| OpenAI Codex / Agents SDK skills | Native | Use `../agents/openai.yaml` and the standard skill folder layout. |
| Claude Code | Native | Put the package under `.claude/skills/anti-slop-design-intelligence/`. |
| OpenCode | Native | Load `SKILL.md` as a skill or point the agent at the folder. |
| Gemini CLI | Via skill/extension loading | Load `SKILL.md` and keep the package together. |
| Generic Markdown agents | Portable | Any agent that can read files can follow `SKILL.md` and load references. |
| IDE assistants | Portable | Provide the folder or paste `SKILL.md` plus selected references. |

The skill assumes the host can read files and follow Markdown instructions.
Vision, browser/search, terminal, and image generation are optional and must be
detected at runtime.

## Python compatibility

- Python 3.10 or newer.
- Tested with Python 3.13.
- Standard library only for the core toolkit.
- Optional: PyYAML for full YAML syntax. Without it, the built-in subset parser
  handles mappings, sequences, scalars, quotes, comments, and block strings.
- Optional: SQLite with FTS5. Without FTS5, the cache uses `LIKE` queries.
  Without SQLite entirely, the filesystem knowledge base still works.

The built-in YAML parser intentionally does not implement anchors, aliases,
tags, multiple documents, or complex flow collections. Use JSON or install
PyYAML when those features are needed.

## Operating systems

The toolkit uses `pathlib` and avoids shell-specific behaviour. It runs on
Linux, macOS, and Windows. Examples use POSIX shell syntax; on Windows use
PowerShell equivalents or run the Python commands directly.

Path safety rejects absolute paths and `..` traversal outside a supplied root.
Symlinks are resolved before the containment check.

## Framework compatibility

ASDI is framework-agnostic. Implementation guidance adapts to the project's
existing stack rather than imposing one. It includes guidance for:

- Semantic HTML and native platform controls
- React, Vue, Svelte, and other component systems
- CSS, SCSS, CSS modules, Tailwind, and CSS-in-JS
- Web, mobile, and desktop conventions
- Static and server-rendered applications

Token exports target CSS custom properties, SCSS variables, Tailwind theme
configuration, and Markdown documentation.

## Capability matrix

| Capability | Required by | If missing |
| --- | --- | --- |
| `filesystem` | Refactor, migration, implementation, local knowledge | Ask for files or provide guidance without editing. |
| `terminal` | Builds, tests, linting, screenshots | Provide commands for the user to run; do not claim they passed. |
| `vision` | Screenshot and moodboard analysis | Ask for a written description or source code. |
| `browser` | URL inspection, current research | Ask for HTML/screenshots or rely on bundled knowledge. |
| `image-generation` | Original imagery | Use licensed, user-owned, or CSS-based alternatives. |

No capability is simulated. Missing capabilities appear as notes in workflow
selection and as limitations in reports.

## Versioning

The package uses schema version `2.0` and toolkit version `2.0.0`. Knowledge
entries, DNA profiles, project profiles, and reference manifests carry schema
versions. Breaking schema changes require a version bump and migration notes.

## Known limitations

- Static anti-slop analysis cannot judge rendered composition, motion, or
  real interaction.
- DNA confidence reflects observation coverage, not objective truth.
- Benchmark scores depend on the evidence the agent supplies.
- Research logs do not verify that a URL is live or that a source is reputable.
- Security scanning is advisory and cannot prove content is safe.
- The YAML subset parser is not a full YAML implementation.
