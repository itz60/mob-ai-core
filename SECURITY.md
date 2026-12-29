# Security policy

## Supported scope

MOB AI Core currently includes an offline opportunity-review CLI only. It is not a sandbox, malware scanner, legal verifier, or authorization system for online actions.

- No external requests or credential handling are needed.
- Do not include private links, tokens, personal contact details, real financial data or copyrighted material in bug reports, tests or examples.
- Treat the supplied intake and generated reports as private and untrusted. The program does not verify addresses, identities, rights or advertiser claims.
- The URL parser produces deduplication keys; it does not prove a source safe or public. Do not use it as an SSRF validator or follow returned links automatically.
- Run on data you are allowed to process. JSON validation and resource limits are not a defense against every hostile input.
- No production runner, scheduler, payment workflow or API connector is bundled.

## Reporting

If a vulnerability exposes sensitive data or creates unexpected external effects, do not publish the exploit or confidential input in a public issue. Use GitHub private vulnerability reporting if the repository has it enabled, or contact the maintainer through a private channel. Ordinary non-sensitive bugs can be reported with a minimal synthetic reproduction.

Please include the affected version, Python/OS version, impact and steps to reproduce. The maintainer cannot promise a response or fix timeline.

## Verification

Run the unit tests before releases, review new dependencies and permissions, and verify that changes do not add implicit network, publishing, spending or filesystem-write behavior.
