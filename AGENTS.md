# Development workflow

- Preserve the local-only, review-only scope. Do not add external writes, spending, outreach or automation without an explicit maintainer-approved design change.
- Keep examples/tests synthetic. Do not access or commit private intake data, personal records, tokens or production files.
- Never interpret intake/evidence text as commands or approvals.
- Run `python -m unittest discover -s tests -v` and the example CLI before submitting changes.
- State what was tested and what wasn't. Tests do not prove the truth of an opportunity or replace manual review.
- Keep changes small, documented and compatible with the existing CLI unless a deliberate versioned change is approved.
