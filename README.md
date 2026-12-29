# MOB AI Core

An offline, human-reviewed opportunity triage tool for independent creators. It helps sort manually gathered opportunities for recorded-music promotion, licensing, remote collaboration and creative commissions—not live appearances.

The first component grew out of a December 2026 local creator-workflow prototype. This repository is an early-stage standalone extraction, not the full private operations system. There are no verified public adoption or download figures yet.

## Why this exists

Creators frequently have to compare loosely structured opportunities across multiple services, with unclear compensation, duplicate listings, potential scams and rights requirements. MOB AI Core provides a deterministic, inspectable review step without a paid AI subscription, an account connection, a crawler, or external service access.

It validates manually supplied records, scores them against a transparent rubric, deduplicates known tracking variants, flags uncertainty and keeps every decision under human control.

## Quick start

Prerequisite: Python 3.11 or newer. No third-party runtime packages, API keys, services, or installs are required beyond Python itself.

From the repository root:

```sh
python opportunity_triage.py examples/intake.json --as-of 2026-12-29
```

The bundled example is synthetic. It contains no real offers or contacts.

On Windows, the PowerShell wrapper is also available:

```powershell
.\Review-Opportunities.ps1 -AsOf 2026-12-29
```

To review your own opportunities, create a **local** JSON file outside this repository and pass its path to the CLI:

```sh
python opportunity_triage.py /path/to/private-intake.json
```

The default scoring date is your current local date. The optional explicit date makes runs reproducible. The program reads only the input specified and prints a JSON report to standard output; it does not write a report unless you choose to redirect output.

## Supported input

The input is a JSON array of up to 500 records (maximum one MiB of UTF-8 data). Each in-scope record looks like this fictional example:

```json
{
  "source": "https://example.org/opportunities/sample",
  "title": "Fictional remote audio brief",
  "evidence": "Synthetic description for demonstration",
  "category": "sync",
  "requires_live_appearance": false,
  "kind": "unknown",
  "advertised_compensation": null,
  "posted": "2026-12-27",
  "ratings": {
    "credibility": 10,
    "fit": 20,
    "pay": 0,
    "network": 5,
    "clarity": 7
  },
  "flags": ["rights_unconfirmed"]
}
```

| Field | Meaning |
|---|---|
| source | Public-looking HTTPS source URL. Never include login tokens, credentials or confidential links. |
| title, evidence | Human-provided summary and source evidence, up to 1000 characters each. |
| category | radio, playlist, sync, licensing, beat_production, remote_collaboration, artwork_commission, creative_freelance |
| requires_live_appearance | Must be explicitly false to include a record. True, missing or unknown is withheld. |
| kind | paid, exposure, collaboration, unknown |
| advertised_compensation | Exact advertised amount/terms as short text, or null if unknown. Never invent an amount. |
| posted | YYYY-MM-DD, or null if unknown. Future dates are rejected. |
| ratings | Human-assigned integer subscores within the rubric below. |
| flags | Optional array from the allowed review flags below. |

### Review rubric (maximum 100 points)

| Factor | Max |
|---|---:|
| Credibility | 20 |
| Skill / project fit | 25 |
| Advertised compensation | 20 |
| Network relevance | 10 |
| Clarity | 10 |
| Recency (computed) | 15 |

Pay points require an explicitly paid opportunity and supplied advertised compensation. Unknown pay is not zero-dollar compensation. Recency is 15 within seven days, 10 within 14 days, 5 within 30 days, and 0 for older or unknown dates. Scores are subjective prioritization, not predictions.

### Review flags

- upfront_fee
- fake_engagement
- suspicious_link
- uncertain_identity
- rights_unconfirmed

The tool propagates flags across duplicate source URLs, marks conflicts in compensation or category, and uses the lower score when duplicate reviewer scores differ. For now, the displayed metadata comes from the first in-scope record, even if a lower score is taken from a subsequent record. A flagged record is marked `hold_for_review`; unflagged records are `owner_review`, not approvals. Flagged records are listed after unflagged records irrespective of score.

Recognized tracking query keys and URL fragments are removed for deduplication; other query keys are retained. If any duplicate is withheld by the appearance/category policy, the entire source is withheld. The summary reports input, withheld and reviewable counts.

## Safety and limitations

- No network calls, ads, scraping, publishing, email, spending, auto-applying, scheduling, or automatic rights commitments.
- Input strings are treated as data, not instructions. There is no model integration or shell execution in the triage code.
- The program checks syntax and scope, not whether a source or its claims are trustworthy; it never visits a URL.
- Live-appearance text detection is a heuristic, not exhaustive and not a substitute for checking terms.
- All opportunities and human-assigned ratings require manual verification. Risk flags are not automated scam detection.
- Output contains the supplied source, evidence and ratings. Keep real intake files and reports private.
- This is a local review utility, not an agent security boundary. It does not implement OS-level permissions, production STOP enforcement, approval signing, job scheduling, or external writes.

See [SECURITY.md](SECURITY.md) for the security model and reporting guidance.

## Tests

```sh
python -m unittest discover -s tests -v
```

The initial release candidate passed 21 local tests with Python 3.12 on Linux. The repository includes a proposed CI matrix for Linux and Windows with Python 3.11–3.13. CI and Windows PowerShell execution have not yet been independently verified.

## Project direction

- Improve validation and duplicate reconciliation through synthetic fixtures.
- Add documented local import formats and evidence provenance.
- Evaluate additional local-only review workflows while retaining human control.
- Expand compatibility tests, documentation, and secure handling of user-supplied data.

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). License: [MIT](LICENSE).
