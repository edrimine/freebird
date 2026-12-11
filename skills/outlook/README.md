# Outlook intelligence — portable Copilot skill

A working read-only foundation for persistent Outlook-derived work tracking. Copilot interprets mail; Python retrieves it, validates structured output, stores durable items and generates reports. No separate AI API, Microsoft Work IQ, M365 Copilot, hosted service or MCP server is required.

**Start here:** copy this entire `outlook` folder into your work repository at `.github/skills/outlook/`. Alternatively, use `~/.copilot/skills/outlook/` for a personal Copilot skill. Keep scripts, schemas and references together. Do not copy the personal-machine test environment or runtime databases into work.

## What works

- Read-only Graph sync through your existing auth/client adapter, account verification, folder delta pagination, immutable IDs, bounded retry and resumable checkpoints.
- SQLite queue and persistent actions, events, follow-ups, important information and reviews; source evidence, relationships, optimistic concurrency, deduplication identities and revisions.
- Copilot JSON handoff with strict validation, transactional batches and idempotent replay.
- Explicit user overrides and scoped preferences, conservative cleanup recommendations, persistent Markdown digests and local search.
- Synthetic examples, deterministic tests, 35 qualitative/operational scenarios and an opt-in read-only Graph smoke test.

**Not implemented:** mailbox mutation, send/reply, calendar/To Do, Teams ingestion, attachment retrieval, server-wide conversation search, automatic semantic classification outside Copilot, unattended scheduling, repository analysis or enterprise retention automation. Semantic correctness and live work authentication still need your work-environment trial. See [implementation checklist](IMPLEMENTATION_CHECKLIST.md).

## Prepare the work environment

Inspect your repository's existing instructions, auth, Graph client and Python conventions first. The assessment at [ASSESSMENT.md](ASSESSMENT.md) describes what was and was not available during development.

With an approved Python 3.11+ environment, from this skill directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

On macOS/Linux use `.venv/bin/python`. If your repository already manages dependencies, add these dependencies through that mechanism instead. The development tests used Python 3.12 and jsonschema 4.26.0; pin dependencies according to your work repository's policy.

Copy `config/settings.example.json` to a private approved location outside source control. Set:

- `data_dir`: absolute approved storage directory outside the repository; do not use cloud-synced personal storage for work data unless approved.
- `expected_account`: your work mailbox address, UPN or Graph user ID.
- Exactly one of `http_adapter` or `token_provider`, pointing to existing importable work code. See [Graph contract](references/graph-integration.md).
- Confirmed user/team profile, timezone, lookback and folders. Defaults are Inbox, 30 days, 20-message batches and dry-run cleanup. Add `sentitems` only when desired.

No credentials belong in this file. Delegated Mail.Read and User.Read are the intended minimum scopes for this implementation; tenant consent and approved AI usage must be checked at work.

## Offline demonstration

```powershell
python scripts/demo.py --data-dir C:/ApprovedScratch/outlook-demo-new
```

Use a new directory. This stages a synthetic training email, applies a pre-authored interpretation and saves a digest. It demonstrates persistence and the handoff contract; it does not demonstrate autonomous language understanding or contact Microsoft. The fixture store is deliberately barred from live synchronization.

## First work run

```powershell
$env:OUTLOOK_CONFIG = 'C:/ApprovedLocalConfig/outlook-settings.json'
python scripts/outlook.py init
python scripts/outlook.py context
python scripts/outlook.py sync --max-pages 5
python scripts/outlook.py messages --limit 20
```

Then ask Copilot: “Use the outlook skill to process this pending batch, reconcile it with existing tracked items, and generate my digest.” Copilot follows SKILL.md, searches current items and prepares a validated JSON result. It applies the result through `apply --file`, then continues with bounded batches. `sync` may need repeated invocations for large initial folders; inspect status and disclose incomplete coverage.

To query without local or remote changes:

```powershell
python scripts/outlook.py items --type action --owner me
python scripts/outlook.py digest
python scripts/outlook.py inbox-plan
```

`digest --save` additionally writes reports. No command in this release modifies Outlook. [CLI reference](references/cli.md) explains all commands, JSON files and errors.

## Work validation

The optional live test checks identity and one Inbox ID, without saving mailbox contents:

```powershell
$env:OUTLOOK_LIVE_CONFIG = 'C:/ApprovedLocalConfig/outlook-settings.json'
python -m unittest discover -s tests -p test_live.py -v
Remove-Item Env:OUTLOOK_LIVE_CONFIG
```

Use only after confirming your organization's policies and adapter behavior. Start with a small read-only sync, inspect pending data locally, test a few interpretations, rerun with no new mail, and verify a reminder updates its existing occurrence. Review ambiguous/sensitive cases and user-correction conflicts before trusting broader processing.

## Recovery and maintenance

Re-run synchronization after interruption: committed pages resume from their checkpoint. Re-run an identical accepted semantic batch safely; a changed batch needs a new ID. Stale message/item errors require rereading current state. Database write locks release automatically when the process exits. Read commands never initialize a database. Before changing schema or moving data, close running commands and take an approved backup of the runtime directory. Schema version 1 initializes transactionally and refuses unsupported versions; future migrations must be added explicitly.

Bodies are cleared after processing by default, but source metadata/evidence, revisions, staging files, reports and backups can remain sensitive. This package does not encrypt SQLite or enforce organizational retention. Review [security and retention](references/security.md).

The supplied [35 scenarios](tests/fixtures/scenarios.json) are synthetic evaluation cases, not a claim that Copilot passed every semantic scenario. Do not add corporate emails to tests. Future development should follow [the checklist](IMPLEMENTATION_CHECKLIST.md) and preserve the no-mutation boundary until a separately tested execution layer is introduced.

The original supplied specification is preserved in `references/original-specification.md` for future development; it is not loaded during routine skill execution. [TEST_RESULTS.md](TEST_RESULTS.md) records local verification and its limits.
