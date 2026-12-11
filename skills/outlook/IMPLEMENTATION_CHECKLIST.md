# Implementation checklist and handoff

## Delivered and locally testable

- [x] Pre-implementation assessment and phased plan; empty-workspace limitation documented.
- [x] Portable `outlook` SKILL.md with progressive domain references and current Copilot discovery layout.
- [x] Existing-client/token-provider adapter contracts; no duplicated authentication flow.
- [x] GET-only Graph transport; account binding; immutable IDs; pagination; throttling; token reset; checkpoint recovery.
- [x] Inbox plus configurable known folders/Sent Items; initial local lookback; bounded runs.
- [x] HTML normalization; metadata and temporary bodies; safe source links.
- [x] SQLite schema versioning, foreign keys, transactions, writer lock, read-only queries.
- [x] Strict schemas for classification, processing, items, overrides, preferences and settings.
- [x] Actions, events, followups, information and reviews; many-to-many evidence and relationships.
- [x] Explicit reconciliation, occurrence identities, stale revision checks, material revision history and idempotent batches.
- [x] Explicit user corrections that survive future interpretations; conflict reviews; scoped preferences.
- [x] Persistent Markdown digest, overdue work, upcoming dates, source freshness, pending backlog, cleanup recommendations.
- [x] Synthetic demo, unit/fake-Graph tests and opt-in read-only live smoke test.

## Required at work before relying on the assistant

- [ ] Inspect repository architecture and reuse its auth/client/config conventions; replace or adapt the portable module boundary where useful.
- [ ] Verify importable adapter against the actual Entra app, delegated scopes, tenant, national cloud and mailbox identity.
- [ ] Confirm approved Copilot processing, runtime storage, OS encryption/ACLs, retention and backup policy.
- [ ] Populate confirmed user/team ownership profile; do not copy the illustrative spec as fact.
- [ ] Run read-only live tests and a bounded real sync; verify large-folder behavior, actual error codes and HTML normalization.
- [ ] Evaluate semantic results with Copilot on approved examples across domains, dates, reminders and sensitive communications.
- [ ] Validate completion/partial-resolution reasoning, recurring identities, user overrides and meaningful source quotes.

## Known limitations / next priorities

- [ ] Automatic expiration/purge and user-directed record removal, including evidence/revision/report retention and secure disposal.
- [ ] Full post-reset folder membership reconciliation; current advisory cleanup may include stale membership after a reset.
- [ ] Efficient updates for read/flag-only changes (currently rehydrated and queued again to favor correctness).
- [ ] Remote conversation search, folder discovery, selectively permitted attachment metadata/content, and more efficient hydration.
- [ ] Richer structured urgency/horizon configuration, saved human review boundary, structured report export and HTML/ICS presentation.
- [ ] Ergonomic override removal, preference deletion/history, merge/unmerge workflows and more granular nested overrides.
- [ ] Schema migration runner beyond version 1; processing-failure audit detail beyond pending queue and surfaced CLI error.
- [ ] Profile-edit commands and richer calendar-aware business-day suggestions (holidays currently not modeled).

## Deliberately deferred feature phases

- [ ] Phase 4 mailbox execution: Mail.ReadWrite, explicit mode/policy gating, durable plans/audit, stale-plan checks, processed folder, moves, flags/categories and safe reversal. No mutation engine exists yet.
- [ ] Phase 5 richer Sent Items/conversation analysis: generic followup model and folder sync exist; semantic evaluation and remote context are still needed.
- [ ] Phase 6 deeper domain and optional repository applicability analysis, explicitly authorized and read-only initially.
- [ ] Phase 7 calendar/To Do/Teams, dashboard, scheduling and other integrations only after the core workflow is validated.

The local tests demonstrate deterministic behavior, not work authentication, enterprise approval, semantic completeness or production readiness. See TEST_RESULTS.md for the actual verification record.
