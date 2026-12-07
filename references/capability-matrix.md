# Capability Matrix

ASDI adapts to what the host can actually do. A missing capability changes the
method, not the honesty of the report. Query the machine-readable matrix with:

```bash
python3 scripts/asdi.py workflow capabilities
```

## Matrix

| Capability | Required by | Enhances | Fallback |
| --- | --- | --- | --- |
| `vision` | none | create, redesign, audit, improve, reference-analysis, design-dna-extraction, multi-reference-fusion, design-comparison, accessibility-audit, responsive-audit, design-system-migration | Ask for a written description, source code, or tokens. Never pretend to see an image. |
| `browser` | none | create, redesign, audit, reference-analysis, design-dna-extraction, multi-reference-fusion, accessibility-audit, responsive-audit, design-research, design-system-migration | Ask for screenshots or exported HTML/source. Do not claim to have visited a URL. |
| `filesystem` | refactor, design-system-migration | create, redesign, audit, improve, design-system, design-dna-extraction, multi-reference-fusion, design-comparison, accessibility-audit, responsive-audit | Work from pasted snippets; return proposed changes as text. |
| `terminal` | none | create, redesign, audit, improve, refactor, accessibility-audit, responsive-audit, design-system-migration | Do not claim builds, lint, tests, or screenshots were run. Provide commands for the user. |
| `image-generation` | none | none | Specify art direction in text or request assets from the user. |

## Detection

Before relying on a capability, check the host environment. Common signals:

- A vision tool or image attachment in the conversation.
- A browser, fetch, or search tool.
- File read/write/edit tools.
- A shell or test runner.
- An image-generation tool.

Do not infer a capability from the user's request. "Analyze this URL" does not
create browser access.

## Degraded workflows

### No vision

- Ask for source code, HTML, tokens, or a written description.
- Use `reference-analysis` only on text or code.
- Mark image-dependent DNA fields `unknown`.
- Do not describe colours, spacing, or fonts as if observed.

### No browser

- Ask the user to paste HTML, screenshots, or exported assets.
- Use bundled knowledge and the user's description.
- Do not cite a live page or claim it was current.

### No filesystem

- Ask for the relevant snippets.
- Provide patches or full file contents as text.
- Do not claim files were edited or tests ran.

### No terminal

- Provide exact commands for the user.
- Ask for output before interpreting it.
- Do not claim a build, lint, or test result.

### No image generation

- Describe art direction, composition, and constraints.
- Request licensed or user-owned assets.
- Use CSS shapes, type, and layout where appropriate.

## Reporting

When a capability is missing, state:

1. What could not be done.
2. What evidence is missing as a result.
3. The closest useful alternative.
4. Which findings remain unverified.

This is more useful than a confident answer built on simulated inspection.
