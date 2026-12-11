# Digest generation

Generate from all persistent items, not just recent email. `digest` is read-only stdout; `digest --save` writes latest.md and timestamped Markdown under the runtime reports directory. `--since ISO_TIMESTAMP` selects a changes boundary; default is the latest successful processing commit's start, not a remembered human review time.

Include personal/team actions, response and decision obligations, other ownership, upcoming dates (7/30/90 days), waiting items, important information, review records, and material changes. Dates beyond the horizon remain on outstanding action records. Past events require outcome confirmation. Explicit information expiry hides expired informational records from the digest but does not delete audit data.

Summarize a few highest-impact priorities in the chat; include due date, current status, next step, applicability uncertainty and source. Do not duplicate full items across sections; upcoming dates may cross-reference them. Escape source content; never render remote images or arbitrary HTML. Only approved Outlook hosts receive clickable source links.

Disclose last full sync per configured folder, last processing commit, pending backlog, partial/failed/interrupted runs and missing attachments. No recent email does not mean no work. Count cleanup recommendations separately from actual changes (always zero in this release). A stale or incomplete digest must say so.
