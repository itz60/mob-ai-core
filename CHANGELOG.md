# Changelog

## 0.1.0 (initial release candidate)

- Extracted offline opportunity review from a pre-existing December 2026 prototype.
- Preserved the behind-the-scenes-only policy, deduplication, manual scoring, and review flags.
- Added stricter URL and input validation, explicit missing-appearance handling and duplicate category/score reconciliation.
- Added review summary counts, synthetic examples, user and maintainer documentation, and test coverage.
- Kept real intake records, private reports, private services and production operations outside the public release candidate.
- Local validation: 21 out of 21 Python tests passed on Linux with Python 3.12; Windows and hosted CI still pending.
