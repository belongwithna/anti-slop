# Platform and Framework Adaptation

ASDI is framework-agnostic. Inspect the actual project before choosing implementation patterns.

## Web

- Prefer semantic HTML and accessible native controls.
- Follow the project's existing framework and routing.
- Use responsive layout primitives and content-driven breakpoints.
- Consider keyboard, pointer, touch, zoom, and reduced-motion users.
- Avoid unnecessary dependencies and layout-shifting assets.

## Mobile

- Respect platform conventions and safe areas.
- Design for touch, readable density, and one-handed reach where relevant.
- Define loading, empty, error, offline, and permission states.
- Avoid directly shrinking desktop layouts into mobile screens.

## Desktop

- Consider keyboard shortcuts only when discoverable and appropriate.
- Use density intentionally for productivity workflows.
- Support window resizing and appropriate focus management.
- Avoid oversized mobile-style controls when desktop conventions improve efficiency.

## Design systems

Define:
- Semantic color tokens rather than scattered raw values.
- Typography roles and scale.
- Spacing and sizing rules.
- Radius, border, elevation, and motion tokens only where useful.
- Component variants and states.
- Accessibility requirements.
- Responsive behavior.
- Usage guidance and anti-patterns.

## Existing project constraints

Before editing:
1. Inspect package/config files and source structure.
2. Identify current framework, version, and styling system.
3. Find existing components, tokens, and tests.
4. Preserve conventions unless there is a reason to change them.
5. Explain any dependency or architectural change.
6. Avoid replacing unrelated project files.
