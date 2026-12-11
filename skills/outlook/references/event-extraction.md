# Events and dates

Dates are structured as `{value, precision, original_text, basis, timezone}`. `precision` is date, datetime or uncertain. Date-only values use YYYY-MM-DD. Exact timestamps require ISO 8601 with an offset; named timezone is optional supporting context. Uncertain values must be null and require review. Do not silently apply America/New_York to an unspecified source timezone; it is a presentation preference.

Date keys distinguish deadline, start, end, effective, opens, closes, recommended_start, requested, expected_response, followup, last_communication and expires. `basis` separates explicit, inferred and recommended dates. Never replace a source deadline with a suggested earlier target.

Resolve relative dates against the original received timestamp and context. Preserve the exact original wording. Missing year, timezone, ambiguous “next Friday,” or contradictory dates may require review rather than guessed precision. Human interpretation of relative dates belongs to Copilot; the application validates and displays the result.

A deadline is normally an action date, not a fabricated calendar event. Scheduled maintenance, enrollment windows, freezes and effective dates can be events. Keep event status separate from preparation action status. A reschedule updates the same occurrence with evidence and revision history. Cancellation requires evidence. A past window remains unconfirmed unless success is explicitly verified. No Outlook calendar objects are created.
