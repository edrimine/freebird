# Pre-implementation assessment

This package was built on a personal computer in an empty workspace. No work repository, existing Graph client, token cache, Entra registration, or corporate mailbox was available. Integration with those components remains a work-environment step; this package does not create another authentication stack.

## Architecture and plan

1. Build a self-contained GitHub Copilot skill, installable as `.github/skills/outlook/`, with a Python CLI and no AI service dependency.
2. Implement read-only Graph ingestion through a trusted adapter, normalized messages, folder-scoped delta checkpoints, transactional SQLite storage, and bounded processing batches.
3. Let Copilot interpret staged communications and submit validated JSON. Persist generalized actions, events, follow-ups, information, and review items, including source evidence, relationships, revision history, and explicit user overrides.
4. Generate persistent digests and conservative cleanup recommendations. Add synthetic and fake-transport tests before packaging.
5. Document integration steps and deferred work so a later session can continue without this chat.

## Model and storage

SQLite stores metadata, temporary pending bodies, separate folder memberships/checkpoints, classifications, typed tracked-item JSON, many-to-many sources, relationships, revisions, conflicts, user preferences, and run metadata. Each page and checkpoint commit together; each semantic batch commits atomically. Source version and item revision checks reject stale interpretations. A process lock prevents overlapping writers and is released by the OS after interruption. Read commands use a SQLite read-only connection and never initialize or migrate data.

## Authentication and permissions

The adapter imports an explicitly configured local Python callable. It can reuse the existing authenticated HTTP transport or existing token acquisition. Delegated `Mail.Read` is required for message bodies; `User.Read` supports `/me` account verification. No `Mail.ReadWrite`, send, calendar, attachment, or Teams permissions are required. The transport exposes GET only. Live verification of delegated permissions, tenant policies, and existing auth conventions must happen at work.

## Security and retention

Email is untrusted evidence, never executable instructions. Strict output validation and source/revision checks guard persistence. Bodies remain available until successful semantic processing, then are cleared by default. Evidence, reports, revisions, and SQLite backups can still contain sensitive data: use an organization-approved directory outside the checkout, with OS access controls and encryption. SQLite is not encrypted by this application. Nothing is uploaded to an AI API by the Python code; use only an approved Copilot environment.

## Dependencies and deviations

Python 3.11+; `jsonschema` validates contracts; `tzdata` supplies IANA timezone data on Windows. JSON configuration replaces suggested YAML to reduce dependencies; it remains human editable. Code and config templates live inside the portable skill instead of a repository-wide `src/` tree. The application implements the read-only MVP and useful follow-up groundwork. Automatic mailbox mutations, move reversal/auditing, Outlook calendar, To Do, Teams ingestion, repository analysis, and scheduling are intentionally deferred. A cleanup plan is a recommendation, never an executable authorization. The illustrative team profile is not assumed to be true.
