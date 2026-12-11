import json
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode
from .common import OutlookError, dumps, now
from .graph import GraphError, check_url
from .normalize import normalize
from .storage import stage

SELECT = "id,subject,receivedDateTime,lastModifiedDateTime,parentFolderId"
FULL = SELECT + ",body,internetMessageId,conversationId,from,toRecipients,ccRecipients,isRead,flag,categories,webLink,hasAttachments,importance"


def synchronize(db, graph, config, max_pages=100, reset=False):
    if db.execute("SELECT 1 FROM metadata WHERE key='fixture'").fetchone():
        raise OutlookError("fixture", "Fixture stores cannot be synchronized with a live mailbox.")
    account = graph.verify_account()
    bound = db.execute("SELECT value FROM metadata WHERE key='account'").fetchone()
    if bound and bound[0] != account:
        raise OutlookError("account_mismatch", "Database belongs to another mailbox; use a separate data directory.")
    run_id = str(uuid.uuid4())
    with db:
        db.execute("INSERT OR IGNORE INTO metadata VALUES('account',?)", (account,))
        db.execute("UPDATE runs SET status='interrupted',completed_at=? WHERE status='running'", (now(),))
        db.execute("INSERT INTO runs VALUES(?,?,?,NULL,'running',NULL)", (run_id, "sync", now()))
    count, pages, incomplete = 0, 0, False
    try:
        for folder in config["folders"]:
            if pages >= max_pages:
                incomplete = True
                break
            state = db.execute("SELECT * FROM sync_state WHERE folder=?", (folder,)).fetchone()
            initial = graph.base + "/me/mailFolders/" + quote(folder, safe="") + "/messages/delta?" + urlencode({"$select": SELECT, "$top": config["batch_size"]})
            cursor = state["cursor"] if state and not reset else None
            # Fixed cutoff per folder; do not roll it forward on each invocation.
            cutoff_key = "cutoff:" + folder
            cutoff_row = db.execute("SELECT value FROM metadata WHERE key=?", (cutoff_key,)).fetchone()
            cutoff = cutoff_row[0] if cutoff_row and not reset else (datetime.now(timezone.utc) - timedelta(days=config["initial_lookback_days"])).isoformat()
            with db:
                db.execute("INSERT INTO metadata VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (cutoff_key, cutoff))
                db.execute("INSERT INTO sync_state(folder,initial_url) VALUES(?,?) ON CONFLICT(folder) DO NOTHING", (folder, initial))
            url = cursor or initial
            did_reset = False
            while pages < max_pages:
                try:
                    page = graph.get(url)
                except GraphError as error:
                    if (error.status == 410 or error.graph_code in ("syncStateNotFound", "InvalidDeltaToken", "ErrorInvalidSyncStateData")) and not did_reset:
                        did_reset = True
                        url = initial
                        with db:
                            db.execute("UPDATE sync_state SET cursor=NULL,error='delta_reset' WHERE folder=?", (folder,))
                        continue
                    raise
                values = page.get("value")
                next_url, delta_url = page.get("@odata.nextLink"), page.get("@odata.deltaLink")
                if not isinstance(values, list) or bool(next_url) == bool(delta_url):
                    raise OutlookError("graph_format", "Delta page needs values and exactly one continuation link.")
                checkpoint = next_url or delta_url
                check_url(checkpoint, graph.base)
                normalized, removed = [], []
                for raw in values:
                    if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
                        raise OutlookError("graph_format", "Delta entry has no valid ID.")
                    if "@removed" in raw:
                        removed.append(raw["id"])
                        continue
                    exists = db.execute("SELECT 1 FROM messages WHERE id=?", (raw["id"],)).fetchone()
                    received = raw.get("receivedDateTime")
                    if received and not exists:
                        try:
                            if datetime.fromisoformat(received.replace("Z", "+00:00")) < datetime.fromisoformat(cutoff):
                                continue
                        except (ValueError, TypeError):
                            raise OutlookError("graph_format", "Invalid received timestamp.") from None
                    try:
                        full = graph.get("/me/messages/" + quote(raw["id"], safe="") + "?" + urlencode({"$select": FULL}))
                    except GraphError as error:
                        if error.status == 404:
                            removed.append(raw["id"])
                            continue
                        raise
                    normalized.append(normalize(full))
                # No network calls inside this transaction. Entire page and cursor are durable together.
                with db:
                    for message in normalized:
                        stage(db, message, folder)
                    for message_id in removed:
                        db.execute("UPDATE memberships SET present=0 WHERE message_id=? AND folder=?", (message_id, folder))
                    db.execute("UPDATE sync_state SET cursor=?,last_success=CASE WHEN ? THEN ? ELSE last_success END,error=NULL WHERE folder=?",
                               (checkpoint, bool(delta_url), now(), folder))
                count += len(normalized)
                pages += 1
                if delta_url:
                    break
                url = next_url
            if pages >= max_pages and next_url:
                incomplete = True
                break
        detail = {"messages_staged": count, "pages": pages, "bounded": incomplete}
        with db:
            db.execute("UPDATE runs SET status=?,completed_at=?,detail=? WHERE id=?",
                       ("partial" if detail["bounded"] else "completed", now(), dumps(detail), run_id))
        return detail
    except Exception as error:
        code = error.code if isinstance(error, OutlookError) else "unexpected_error"
        with db:
            db.execute("UPDATE runs SET status='failed',completed_at=?,detail=? WHERE id=?", (now(), dumps({"error": code}), run_id))
            db.execute("UPDATE sync_state SET error=? WHERE folder=?", (code, folder))
        raise
