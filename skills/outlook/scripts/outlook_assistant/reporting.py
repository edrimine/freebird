import html
import json
import re
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from .common import now
from .processing import TERMINAL
from .storage import item_view, status


def clean(text):
    # Escape Markdown syntax and HTML; never embed remote images from a message.
    text = html.escape(str(text), quote=True)
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text)
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~-])", r"\\\1", text)


def source_link(db, item_id):
    for row in db.execute("SELECT m.metadata FROM sources s JOIN messages m ON m.id=s.message_id WHERE item_id=?", (item_id,)):
        url = json.loads(row[0]).get("webLink") or ""
        parsed = urlsplit(url)
        if parsed.scheme == "https" and parsed.hostname in ("outlook.office.com", "outlook.office365.com", "outlook.live.com", "outlook.office365.us", "outlook-dod.office365.us", "partner.outlook.cn") and not parsed.username:
            return "[source](" + url.replace("(", "%28").replace(")", "%29").replace(" ", "%20").replace("\n", "").replace("\r", "") + ")"
    return "source retained locally"


def local_date(value, timezone):
    if not value or value["precision"] == "uncertain":
        return None
    if value["precision"] == "date":
        return date.fromisoformat(value["value"])
    return datetime.fromisoformat(value["value"].replace("Z", "+00:00")).astimezone(ZoneInfo(timezone)).date()


def list_items(db, query="", kind=None, owner=None, state=None):
    result = []
    for row in db.execute("SELECT * FROM items ORDER BY updated_at DESC"):
        item = item_view(db,row)
        if kind and item["type"] != kind or owner and item["owner"] != owner or state and item["status"] != state:
            continue
        if query.casefold() not in (item["title"] + " " + item["description"] + " " + " ".join(item["domains"]) + " " + " ".join(item["entities"])).casefold():
            continue
        result.append(item)
    return result


def inbox_plan(db, config):
    preferences = [json.loads(r[0]) for r in db.execute("SELECT data FROM preferences")]
    plan = []
    for row in db.execute("SELECT m.* FROM messages m JOIN memberships f ON f.message_id=m.id WHERE f.folder='inbox' AND f.present=1"):
        meta, classification = json.loads(row["metadata"]), json.loads(row["classification"]) if row["classification"] else None
        disposition, reason = "retain", "Not yet successfully processed."
        linked = [json.loads(r[0]) for r in db.execute("SELECT i.data FROM items i JOIN sources s ON s.item_id=i.id WHERE s.message_id=?", (row["id"],))]
        reviews = db.execute("SELECT 1 FROM reviews WHERE message_id=? AND resolved=0", (row["id"],)).fetchone()
        sender = ((meta.get("from") or {}).get("emailAddress") or {}).get("address", "").casefold()
        rules = [p for p in preferences if p["sender"].casefold() == sender and p["subject_contains"].casefold() in (meta.get("subject") or "").casefold()]
        if classification:
            c = classification
            dangerous = (c["review_required"] or c["sensitive"] or c["attachment_needed"] or reviews
                         or c["requires_response"] or c["relationship"] == "direct"
                         or c["importance"] in ("high", "critical")
                         or any(x["type"] in ("action", "followup", "review") and x["status"] not in TERMINAL or x["review_required"] for x in linked))
            if dangerous:
                reason = "Review, direct correspondence, response, important message, or unresolved obligation."
            elif any(p["disposition"] == "retain" for p in rules):
                reason = "Explicit user retain preference."
            elif any(p["disposition"] == "archive_candidate" for p in rules):
                disposition, reason = "archive_candidate", "Explicit scoped user preference; recommendation only."
            elif ((c["routine"] and config["inbox"]["archive_routine_notices"])
                  or (c["redundant"] and config["inbox"]["archive_redundant_reminders"])):
                disposition, reason = "archive_candidate", "Processed routine or redundant notice; recommendation only."
            else:
                reason = "Conservative default retention."
        plan.append({"message_id":row["id"], "message_version":row["version"], "subject":meta.get("subject"),
                     "disposition":disposition,"reason":reason,"original_folder":row["original_folder"]})
    return {"generated_at":now(), "mode":"dry_run", "executable":False, "mailbox_changes_applied":0, "messages":plan}


def digest(db, config, since=None, today=None):
    timezone = config["timezone"]
    today = today or datetime.now(ZoneInfo(timezone)).date()
    snapshot = status(db)
    all_items = list_items(db)
    active = [i for i in all_items if i["status"] not in TERMINAL]
    rank = {"critical":0,"high":1,"normal":2,"low":3}
    active.sort(key=lambda i: (rank[i["importance"]], local_date(i["dates"].get("deadline"),timezone) or date.max, i["title"]))
    sections = {k:[] for k in ["Personal actions","Team actions","Responses and decisions","Other responsibilities","Upcoming dates","Waiting on others","Important information","Requires review"]}
    overdue = []
    for item in active:
        dates = item["dates"]
        due = local_date(dates.get("deadline"), timezone)
        suffix = ""
        if due:
            suffix = f"; due {due}"
            if due < today:
                overdue.append(item)
                suffix += " — OVERDUE"
        label = (f"{clean(item['title'])} [{clean(item['id'])}] — {clean(item['status'])}, {clean(item['importance'])}{suffix}; "
                 f"ownership {clean(item['assignment'])}, relevance {clean(item['relevance'])}. "
                 f"{clean(item['priority_reason'])} Next: {clean(item['next_step'])} {source_link(db,item['id'])}")
        if item["review_required"] or item["type"] == "review":
            sections["Requires review"].append(label)
        elif item["type"] == "followup":
            timing = []
            for key in ("requested", "expected_response", "followup", "last_communication"):
                if key in dates:
                    timing.append(f"{key}: {dates[key]['value'] or dates[key]['original_text']} ({dates[key]['basis']})")
            sections["Waiting on others"].append(label + " " + clean("; ".join(timing)))
        elif item["type"] == "information":
            expiry = local_date(dates.get("expires"), timezone)
            if not expiry or expiry >= today:
                sections["Important information"].append(label)
        elif item["type"] == "action":
            section = "Responses and decisions" if item["subtype"] in ("response","approval","decision") else "Personal actions" if item["owner"] == "me" else "Team actions" if item["owner"] in ("team","application_team","shared") else "Other responsibilities"
            sections[section].append(label)
        if item["type"] == "event":
            if not dates:
                sections["Requires review"].append(label + " No schedule captured.")
            # Past windows are explicitly unconfirmed; never silently mark complete.
            event_dates = [local_date(v,timezone) for k,v in dates.items() if k in ("start","end","effective","opens","closes")]
            known = [d for d in event_dates if d]
            if known and max(known) < today:
                sections["Requires review"].append(label + " Scheduled date passed; outcome is unconfirmed.")
    dated = []
    for item in active:
        for kind, value in item["dates"].items():
            d = local_date(value, timezone)
            if d and today <= d <= today + timedelta(days=90):
                horizon = "7 days" if d <= today + timedelta(days=7) else "30 days" if d <= today + timedelta(days=30) else "90 days"
                dated.append((d, f"{d} — {clean(item['title'])}: {kind} ({clean(value['basis'])}; {horizon}); {clean(value['original_text'])}"))
    sections["Upcoming dates"] = [line for _,line in sorted(dated)]
    for row in db.execute("SELECT id,reason,item_id,message_id FROM reviews WHERE resolved=0"):
        sections["Requires review"].append(f"Review {row['id']}: {clean(row['reason'])}; item {clean(row['item_id'] or '')}; message {clean(row['message_id'] or '')}")
    lines = ["# Outlook work digest", "", f"Generated {now()}; presentation timezone {timezone}.", "",
             f"{len(active)} outstanding records; {len(overdue)} overdue actions; {snapshot['messages'].get('pending',0)} messages pending interpretation.",
             "Mailbox changes applied: 0. Cleanup is recommendation-only.", ""]
    for name, entries in sections.items():
        lines.extend(["## " + name, ""] + (["- " + v for v in entries] or ["None recorded."]) + [""])
    if since is None:
        last = db.execute("SELECT started_at FROM runs WHERE kind='process' AND status='completed' ORDER BY started_at DESC LIMIT 1").fetchone()
        since = last[0] if last else "0001-01-01"
    changes = db.execute("SELECT item_id,revision,reason,actor FROM revisions WHERE created_at>=? ORDER BY seq", (since,)).fetchall()
    lines += ["## Changes", "", f"Changes since {clean(since)} (use --since for a chosen review boundary).", ""]
    lines += [f"- {clean(r['item_id'])} revision {r['revision']} ({r['actor']}): {clean(r['reason'])}" for r in changes] or ["No changes recorded."]
    lines += ["", "## Freshness and limitations", ""]
    for folder in config["folders"]:
        source = next((s for s in snapshot["sources"] if s["folder"] == folder), None)
        lines.append(f"- {clean(folder)}: last full sync {clean(source['last_success'] if source else 'never')}; error {clean(source['error'] if source else 'not synchronized')}.")
    last_process = db.execute("SELECT completed_at FROM runs WHERE kind='process' AND status='completed' ORDER BY completed_at DESC LIMIT 1").fetchone()
    lines += [f"- Last processing commit: {clean(last_process[0] if last_process else 'never')}.",
              "- Initial lookback bounds history; unconfigured folders and unread attachments are not analyzed.",
              "- Copilot interpretations require evidence and may need correction; no completion is inferred from elapsed time."]
    failed = [r for r in snapshot["recent_runs"] if r["status"] != "completed"]
    for run in failed:
        lines.append(f"- Run {clean(run['id'])}: {clean(run['status'])} ({clean(run['kind'])}).")
    plan = inbox_plan(db,config)
    candidates = sum(m["disposition"] == "archive_candidate" for m in plan["messages"])
    lines += [f"- Inbox: {candidates} archive candidates; {len(plan['messages'])-candidates} retained recommendations.", ""]
    return "\n".join(lines)
