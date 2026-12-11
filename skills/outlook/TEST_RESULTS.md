# Local verification — 2026-12-11

Environment: Windows, bundled Python 3.12, jsonschema 4.26.0. Validation dependencies were installed into the development workspace, not the system Python. No corporate repository, mailbox, credentials or real email was accessed.

## Results

- **49 automated tests passed.** One additional live Graph test was skipped by default (50 discovered total).
- **Skill validation passed** using the skill-creator quick validator.
- **Offline CLI demonstration passed:** init → import synthetic fixture → apply pre-authored interpretation → generate and save persistent digest.

Tests cover transactional rollback (including process termination), idempotency, duplicate retrieval, stale source/item rejection, reminder reconciliation, recurring occurrences, override conflicts, completion evidence, event rescheduling, past-event uncertainty, partial follow-up responses, date validation, strict output schemas, HTML normalization, report escaping, read-only database integrity, overlapping-writer rejection, conservative cleanup, account mismatch, Graph URL boundaries, throttling, expired auth, pagination/resume, delta reset, hydration failure and deleted-source persistence.

The injection fixture test establishes that Python stores email as data and does not execute it. It does **not** prove that an arbitrary Copilot model will resist every prompt injection. Likewise, exact-quote checks validate provenance text, not the correctness of interpretation.

## Not tested here

- Existing work Graph authentication, consent, token refresh, client behavior, tenant policies or live API responses.
- Real mailbox volume/performance, sensitive content handling or organizational retention compliance.
- Copilot semantic accuracy across the 35 supplied evaluation scenarios.
- Mailbox mutation, calendar, Teams and other deferred capabilities (not implemented).

Run `python -m unittest discover -s tests -v` after installing requirements to reproduce deterministic tests. Use README.md for the explicit opt-in live read-only test and offline demonstration.
