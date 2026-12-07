# OpenCode Adapter

## Install

Place the package in a skills directory configured for OpenCode, or keep it in
the project and load `SKILL.md` explicitly. The package is self-contained; do
not copy only the top-level Markdown file.

```text
.opencode/skills/anti-slop-design-intelligence/
```

The exact directory is configuration-dependent. If OpenCode's skill loader is
not configured, ask the agent to read `SKILL.md` and the referenced files.

## Load

```text
Use the anti-slop-design-intelligence skill for this redesign.
```

or:

```text
Read .opencode/skills/anti-slop-design-intelligence/SKILL.md and follow it.
```

## Capabilities

OpenCode sessions may expose `filesystem`, `terminal`, and other tools through
the host configuration.

| Capability | Use | If unavailable |
| --- | --- | --- |
| `filesystem` | Inspect and edit the project, knowledge, and references. | Ask for pasted snippets; return proposed text. |
| `terminal` | Run `../scripts/asdi.py`, tests, and builds. | Provide commands; do not claim results. |
| `vision` | Inspect images only if an image-capable tool/model is active. | Ask for source, HTML, tokens, or a description. |
| `browser` | Inspect URLs only if a browser/fetch tool is active. | Ask for screenshots or exported HTML; do not claim a visit. |

Do not assume a tool exists because a similar tool exists in another host.

## Recommended flow

1. `python3 scripts/asdi.py doctor`
2. `python3 scripts/asdi.py workflow select --request "<request>" --capabilities ...`
3. Load the selected workflow's references.
4. Run deterministic checks through the CLI.
5. Report checks performed and limitations.

## Notes

- Use project-local `design-profiles/` and `design-references/` only with
  explicit user intent.
- Keep changes consistent with the project's stack and conventions.
- Scan downloaded or pasted content before treating it as evidence.
- Never claim rendering, vision, or browser inspection without the capability.
