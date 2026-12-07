# Design Validation Rubric

Score each dimension from 0 to 5, then calculate the weighted total. Use evidence, not vibes.

| Dimension | Weight | Evaluation |
|---|---:|---|
| Visual identity and originality | 20 | Distinctive, coherent, context-appropriate direction |
| Visual hierarchy | 15 | Clear prioritization and scanability |
| Context relevance | 15 | Fits product, audience, content, and task |
| Layout composition | 15 | Effective grid, density, spacing, and responsive logic |
| Typography | 10 | Readability, hierarchy, and appropriate roles |
| Usability and accessibility | 10 | Understandable, operable, inclusive interactions |
| Consistency | 10 | Coherent tokens, components, and states |
| Interaction quality | 5 | Useful feedback and purposeful motion |

Weighted score = sum((dimension_score / 5) * weight).

## Interpretation

- 90–100: strong direction; still check critical gates.
- 80–89: good; refine specific weaknesses.
- 70–79: meaningful improvements required.
- Below 70: revisit the direction or implementation.

These thresholds are internal heuristics, not an industry certification.

## Critical gates (pass/fail)

A high weighted score cannot override a critical failure:
- Primary task cannot be completed.
- Essential text or controls are unreadable.
- Keyboard access or focus is broken for core flows.
- Important controls lack labels or accessible names.
- Mobile layout clips or blocks core functionality.
- Contrast or state communication creates a serious barrier.
- Existing required functionality has been removed.
- Interface contains fabricated business facts presented as real.

## Evidence format

For each finding, include:
- Location/component.
- Observed issue.
- User impact.
- Severity: critical / high / medium / low.
- Recommended fix.
- Verification status.

## Validation checklist

- [ ] Matches the approved creative direction.
- [ ] Primary task and hierarchy are clear.
- [ ] Content is specific and credible.
- [ ] Typography and spacing are consistent.
- [ ] Responsive behavior is checked at representative sizes when tools permit.
- [ ] Keyboard focus and control states are checked when tools permit.
- [ ] Contrast and semantic structure are reviewed.
- [ ] Motion is purposeful and reduced-motion is considered.
- [ ] Existing behavior is preserved or intentionally changed.
- [ ] Build, lint, and tests are run when available.
- [ ] Untested areas and limitations are disclosed.
