# Inbox policy

This version implements dry-run recommendations only, with no mailbox execution command. Even an explicit archive request can only generate a candidate list until the future mutation layer is implemented and tested. State this plainly; do not claim a move occurred.

The Python planner rejects candidates that are unprocessed, uncertain, sensitive, attachment-dependent, high-importance, direct correspondence, response-required, or linked to unresolved actions/followups/reviews. Explicit retain preferences win. Successfully processed routine/redundant notices and explicitly approved scoped rules may yield archive candidates. Body removal happens only after successful persistence. Items remain independent of inbox membership.

Confidence alone never authorizes anything. No permanent deletion, sending, replying, meeting acceptance/decline, category/flag mutation, mark-read, or folder creation is implemented. Unread state is untouched.

Before implementing future moves: inspect existing Graph clients; verify delegated Mail.ReadWrite; require configured write mode and policy authorization; bind plans to mailbox, source versions, policy version and destination; re-fetch before applying; audit intent and result durably; reconcile uncertain outcomes before retry; preserve original folders and unread state; support reversal; test interruption and stale plans. A dedicated Processed by Outlook Assistant folder is preferred over elaborate category folders. Keep this extension disabled until work-environment validation.
