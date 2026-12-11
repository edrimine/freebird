# CLI and JSON handoff

All examples start with `python scripts/outlook.py --config ABSOLUTE_SETTINGS_PATH` from the skill directory, or use an absolute script path. Set OUTLOOK_CONFIG to avoid repeating the config argument. All commands emit JSON except digest (Markdown). Errors are JSON on stderr. Exit codes: 0 success; 2 validation/configuration/Graph failure; 3 retryable local concurrency/version conflict; 4 local I/O/database failure; 130 interruption. argparse usage errors use its conventional exit 2 and text.

## Commands

| Command | Effect |
|---|---|
| `init` | Initialize schema version 1 in configured directory |
| `context` | Read profile, preferences, policy and freshness |
| `status` | Read counts, sync state and recent runs |
| `sync --max-pages 100 [--reset]` | Read Graph and write local queue/checkpoints |
| `import-fixture --file FILE [--folder inbox]` | Stage synthetic Graph-format messages in a fixture-only store |
| `messages [--limit 20]` | Read pending messages and exact versions |
| `messages --id ID` | Read one local message; processed body may be cleared |
| `messages --conversation ID` | Read bounded local conversation context |
| `items [--query TEXT] [--type action] [--owner me] [--status open]` | Search persistent items |
| `items --id UUID` | Read full item, current revision and sources |
| `apply --file FILE` | Atomically validate/commit a semantic batch |
| `revisions UUID` | Read material history |
| `override --file FILE` | Persist an explicit user correction and field locks |
| `preferences` / `preference-set --file FILE` | Read or persist explicit scoped rules |
| `reviews` | Read unresolved conflicts/reviews |
| `reviews --resolve N --reason TEXT` | Record explicit review resolution |
| `inbox-plan` | Read recommendation-only cleanup plan |
| `digest [--since TIMESTAMP]` | Read persistent Markdown digest |
| `digest --save` | Also write runtime reports/latest.md and timestamped history |

Read commands open mode=ro and do not create a DB, lock, reports or run records. `sync` and `apply` are dry-run with respect to Outlook but write local state. There is no `inbox apply` or `undo` command. Never fabricate one.

## Processing batch

Use schemas/processing-result.json and examples/processing-result.json. Each message has message_id, message_version (copied from pending output), classification and operations. Each operation supplies op, UUID item_id, expected_revision, full item, exact source evidence and a change reason. Create uses revision 0; update uses the current positive revision and full replacement item. Copy existing immutable type/identity. The batch has a fresh UUID and a relationships array (possibly empty). Reference IDs must exist after operations. Updates within a multi-message batch must use incremented revisions when an earlier operation changes the same item. For simplicity, use one-message batches for related reminders.

Required item fields and enums are in schemas/tracked-item.json. Do not omit empty arrays or required empty-string fields. `identity` is optional. A source quote must literally appear in the normalized subject or body. Completion evidence must also be present for a semantic completion. One message can have no operations when nothing needs durable tracking. A whole batch rolls back on validation, stale version, identity, evidence or relationship failure.

## Explicit correction

```json
{
  "item_id": "10000000-0000-4000-8000-000000000001",
  "expected_revision": 1,
  "changes": {"status": "completed", "completion_evidence": "User confirmed completion."},
  "reason": "User explicitly confirmed completion today."
}
```

The CLI records the correction as user authority; the agent must only invoke it for actual user feedback. It cannot technically authenticate the human origin of a local JSON file. No automatic policy learning is implemented.

## Explicit preference

```json
{
  "id": "weekly-newsletter",
  "sender": "newsletter@example.org",
  "subject_contains": "Weekly digest",
  "disposition": "archive_candidate",
  "reason": "User approved this recurring notification scope.",
  "user_approved": true
}
```

An empty subject_contains matches every message from that exact sender; use only when the user explicitly requests that breadth. This still cannot override hard retention checks or execute a move.
