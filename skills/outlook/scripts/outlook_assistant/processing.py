import json
import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from .common import OutlookError, dumps, fingerprint, now, validate

STATUSES = {
    "action": {"open","needs_review","needs_investigation","planned","in_progress","waiting","blocked","completed","dismissed","not_applicable","cancelled"},
    "event": {"announced","scheduled","in_progress","postponed","cancelled","confirmed_completed","unknown","needs_review"},
    "followup": {"open","waiting","blocked","resolved","cancelled","needs_review"},
    "information": {"active","expired","dismissed","needs_review"},
    "review": {"open","resolved","dismissed","needs_review"},
}
TERMINAL = {"completed","confirmed_completed","resolved","dismissed","not_applicable","cancelled","expired"}


def validate_item(item, user=False):
    validate(item, "tracked-item")
    if item["status"] not in STATUSES[item["type"]]:
        raise OutlookError("validation", "Status is invalid for this item type.")
    if item["status"] in ("completed", "confirmed_completed", "resolved") and not item["completion_evidence"].strip() and not user:
        raise OutlookError("completion_evidence", "Completion or resolution requires evidence.")
    for key, value in item["dates"].items():
        try:
            if value["timezone"]:
                ZoneInfo(value["timezone"])
            if value["precision"] == "uncertain":
                if value["value"] is not None or not item["review_required"]:
                    raise ValueError()
            elif value["precision"] == "date":
                parsed = date.fromisoformat(value["value"])
                if parsed.isoformat() != value["value"]:
                    raise ValueError()
            else:
                parsed = datetime.fromisoformat(value["value"].replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    raise ValueError()
            if key in ("recommended_start", "followup") and value["basis"] == "recommended":
                pass
        except (ValueError, TypeError, AttributeError, ZoneInfoNotFoundError):
            raise OutlookError("date_validation", "Dates require ISO dates, offset timestamps, or uncertain/null with review.") from None
    start, end = item["dates"].get("start"), item["dates"].get("end")
    if start and end and start["precision"] == end["precision"] != "uncertain":
        parse = date.fromisoformat if start["precision"] == "date" else lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
        if parse(end["value"]) < parse(start["value"]):
            raise OutlookError("date_validation", "Event end precedes start.")


def identity_key(item):
    identity = item.get("identity")
    return fingerprint({"type": item["type"], **identity}) if identity else None


def write_revision(db, item_id, before, after, revision, reason, actor):
    db.execute("INSERT INTO revisions(item_id,revision,before_data,after_data,reason,actor,created_at) VALUES(?,?,?,?,?,?,?)",
               (item_id, revision, dumps(before) if before else None, dumps(after), reason, actor, now()))


def apply_batch(db, payload, retain_bodies=False):
    started_at = now()
    validate(payload, "processing-result")
    digest = fingerprint(payload)
    existing = db.execute("SELECT * FROM batches WHERE id=?", (payload["batch_id"],)).fetchone()
    if existing:
        if existing["payload_hash"] != digest:
            raise OutlookError("batch_conflict", "Batch ID already used with different content.")
        return json.loads(existing["result"])
    seen = set()
    result = {"processed": 0, "created": 0, "updated": 0, "conflicts": 0}
    with db:
        for entry in payload["messages"]:
            mid = entry["message_id"]
            if mid in seen:
                raise OutlookError("duplicate_message", "A batch may include a message only once.")
            seen.add(mid)
            message = db.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
            if not message or message["version"] != entry["message_version"] or message["state"] != "pending":
                raise OutlookError("stale_message", "Message changed or is already processed; obtain a fresh pending batch.")
            meta = json.loads(message["metadata"])
            evidence_text = (meta.get("subject") or "") + "\n" + (message["body"] or "")
            for op in entry["operations"]:
                item = op["item"]
                validate_item(item)
                if op["evidence"] not in evidence_text:
                    raise OutlookError("evidence", "Supporting quote must appear verbatim in the staged subject or body.")
                if item["status"] in ("completed", "confirmed_completed", "resolved") and item["completion_evidence"] not in evidence_text:
                    raise OutlookError("evidence", "Completion evidence must appear in the staged source.")
                old = db.execute("SELECT * FROM items WHERE id=?", (op["item_id"],)).fetchone()
                before = json.loads(old["data"]) if old else None
                if op["op"] == "create":
                    if old or op["expected_revision"] != 0:
                        raise OutlookError("item_conflict", "Creation requires a new ID and expected_revision 0.")
                    key = identity_key(item)
                    if key and db.execute("SELECT 1 FROM items WHERE identity_key=?", (key,)).fetchone():
                        raise OutlookError("identity_conflict", "Existing occurrence found; inspect it and submit an explicit update.")
                    db.execute("INSERT INTO items VALUES(?,?,1,?,?,?)", (op["item_id"], dumps(item), key, now(), now()))
                    write_revision(db, op["item_id"], None, item, 1, op["reason"], "copilot")
                    result["created"] += 1
                else:
                    if not old or old["revision"] != op["expected_revision"]:
                        raise OutlookError("stale_item", "Item revision changed; re-read and reconcile before retrying.")
                    if before["type"] != item["type"] or before.get("identity") != item.get("identity"):
                        raise OutlookError("identity_conflict", "Updates cannot change type or identity; review the match.")
                    item = dict(item)
                    for override in db.execute("SELECT * FROM overrides WHERE item_id=?", (op["item_id"],)):
                        preferred = json.loads(override["value"])
                        if item.get(override["field"]) != preferred:
                            db.execute("INSERT INTO reviews(item_id,message_id,reason,created_at) VALUES(?,?,?,?)",
                                       (op["item_id"], mid, "New interpretation conflicts with explicit user override: " + override["field"], now()))
                            item[override["field"]] = preferred
                            result["conflicts"] += 1
                    validate_item(item, user=True)
                    if item != before:
                        revision = old["revision"] + 1
                        db.execute("UPDATE items SET data=?,revision=?,updated_at=? WHERE id=?", (dumps(item), revision, now(), op["item_id"]))
                        write_revision(db, op["item_id"], before, item, revision, op["reason"], "copilot")
                        result["updated"] += 1
                db.execute("INSERT INTO sources VALUES(?,?,?) ON CONFLICT(item_id,message_id) DO UPDATE SET evidence=excluded.evidence",
                           (op["item_id"], mid, op["evidence"]))
            classification = entry["classification"]
            if classification["review_required"] or classification["attachment_needed"] or classification["sensitive"]:
                db.execute("INSERT INTO reviews(message_id,reason,created_at) VALUES(?,?,?)", (mid, classification["reason"], now()))
            db.execute("UPDATE messages SET state='processed',classification=?,processed_at=?,body=CASE WHEN ? THEN body ELSE NULL END WHERE id=?",
                       (dumps(classification), now(), retain_bodies, mid))
            result["processed"] += 1
        for relationship in payload["relationships"]:
            if relationship["source_id"] == relationship["target_id"]:
                raise OutlookError("relationship", "Self relationships are not supported.")
            for key in ("source_id", "target_id"):
                if not db.execute("SELECT 1 FROM items WHERE id=?", (relationship[key],)).fetchone():
                    raise OutlookError("relationship", "Relationship target does not exist.")
            db.execute("INSERT OR IGNORE INTO relationships VALUES(?,?,?)", (relationship["source_id"],relationship["target_id"],relationship["kind"]))
        db.execute("INSERT INTO batches VALUES(?,?,?)", (payload["batch_id"], digest, dumps(result)))
        db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?)", (payload["batch_id"], "process", started_at, now(), "completed", dumps(result)))
    return result


def apply_override(db, payload):
    validate(payload, "override")
    row = db.execute("SELECT * FROM items WHERE id=?", (payload["item_id"],)).fetchone()
    if not row or row["revision"] != payload["expected_revision"]:
        raise OutlookError("stale_item", "Read current item before applying a correction.")
    before = json.loads(row["data"])
    after = {**before, **payload["changes"]}
    validate_item(after, user=True)
    with db:
        for key, value in payload["changes"].items():
            db.execute("INSERT INTO overrides VALUES(?,?,?,?,?) ON CONFLICT(item_id,field) DO UPDATE SET value=excluded.value,reason=excluded.reason,created_at=excluded.created_at",
                       (row["id"], key, dumps(value), payload["reason"], now()))
        db.execute("UPDATE items SET data=?,revision=revision+1,updated_at=? WHERE id=?", (dumps(after),now(),row["id"]))
        write_revision(db,row["id"],before,after,row["revision"]+1,payload["reason"],"user")
    return {"id":row["id"],"revision":row["revision"]+1}
