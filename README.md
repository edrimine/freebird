# Freebird

Reusable agent skills.

## Outlook intelligence

The [Outlook skill](skills/outlook/SKILL.md) provides a Python CLI, read-only Microsoft Graph integration, persistent work tracking, and personal work digests.

See its [setup instructions](skills/outlook/README.md), [test results](skills/outlook/TEST_RESULTS.md), and [implementation checklist](skills/outlook/IMPLEMENTATION_CHECKLIST.md).

To enable discovery in a work repository, copy `skills/outlook` into that repository's `.github/skills/outlook` directory. Alternatively, install the folder in `~/.copilot/skills/outlook` for personal use. Configure the existing work authentication adapter and an approved runtime data directory before live use.

Mailbox modification is disabled. Live work integration and semantic interpretation still require validation in the intended environment.
