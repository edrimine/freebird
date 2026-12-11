import argparse
import json
import os
import sqlite3
import sys
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path
from .common import OutlookError, dumps, load_config, now, read_json, validate
from .graph import Graph
from .normalize import normalize
from .processing import apply_batch, apply_override
from .reporting import digest, inbox_plan, list_items
from .storage import connect, get_item, message_view, stage, status, writer_lock
from .sync import synchronize


def parser():
    p = argparse.ArgumentParser(description="Local Outlook intelligence. No mailbox writes are implemented.")
    p.add_argument("--config", default=os.environ.get("OUTLOOK_CONFIG"), help="Trusted settings JSON path (or OUTLOOK_CONFIG)")
    sub = p.add_subparsers(dest="command",required=True)
    for name in ("init", "status", "inbox-plan", "preferences", "context"):
        sub.add_parser(name)
    sync = sub.add_parser("sync")
    sync.add_argument("--max-pages",type=int,default=100)
    sync.add_argument("--reset",action="store_true",help="Restart enumeration with configured lookback; preserve tracked work")
    fixture = sub.add_parser("import-fixture")
    fixture.add_argument("--file",required=True)
    fixture.add_argument("--folder",default="inbox")
    msg = sub.add_parser("messages")
    msg.add_argument("--id")
    msg.add_argument("--conversation")
    msg.add_argument("--limit",type=int,default=20)
    items = sub.add_parser("items")
    items.add_argument("--id")
    items.add_argument("--query",default="")
    items.add_argument("--type",choices=["action","event","followup","information","review"])
    items.add_argument("--owner")
    items.add_argument("--status")
    for name in ("apply", "override", "preference-set"):
        action = sub.add_parser(name)
        action.add_argument("--file",required=True)
    rev = sub.add_parser("revisions")
    rev.add_argument("item_id")
    review = sub.add_parser("reviews")
    review.add_argument("--resolve",type=int)
    review.add_argument("--reason")
    report = sub.add_parser("digest")
    report.add_argument("--since")
    report.add_argument("--save",action="store_true",help="Save latest and timestamped reports; otherwise strictly read-only")
    return p


def run(args):
    if not args.config:
        raise OutlookError("configuration", "Supply --config or OUTLOOK_CONFIG; copy config/settings.example.json first.")
    config = load_config(args.config)
    command = args.command
    writing = command in ("init","sync","import-fixture","apply","override","preference-set") or (command == "reviews" and args.resolve is not None) or (command == "digest" and args.save)
    with writer_lock(config["data_dir"]) if writing else nullcontext():
        db = connect(config["data_dir"], readonly=not writing)
        try:
            if command in ("init","status"):
                return status(db)
            if command == "context":
                return {"profile":config["profile"],"timezone":config["timezone"],"inbox":config["inbox"],
                        "preferences":[json.loads(r[0]) for r in db.execute("SELECT data FROM preferences")], "status":status(db)}
            if command == "sync":
                if not 1 <= args.max_pages <= 10000:
                    raise OutlookError("validation", "max-pages must be between 1 and 10000.")
                return synchronize(db,Graph(config),config,args.max_pages,args.reset)
            if command == "import-fixture":
                data = read_json(args.file)
                if not isinstance(data,list):
                    raise OutlookError("validation", "Fixture must contain a JSON array of Graph messages.")
                if db.execute("SELECT 1 FROM metadata WHERE key='account'").fetchone():
                    raise OutlookError("fixture", "Use a separate fixture database, never a mailbox-bound database.")
                with db:
                    db.execute("INSERT OR IGNORE INTO metadata VALUES('fixture','true')")
                    for raw in data:
                        stage(db,normalize(raw),args.folder)
                return {"staged":len(data)}
            if command == "messages":
                if not 1 <= args.limit <= 100:
                    raise OutlookError("validation", "limit must be between 1 and 100.")
                if args.id:
                    rows = db.execute("SELECT * FROM messages WHERE id=?",(args.id,)).fetchall()
                elif args.conversation:
                    rows = [r for r in db.execute("SELECT * FROM messages") if json.loads(r["metadata"]).get("conversationId") == args.conversation][:args.limit]
                else:
                    rows = db.execute("SELECT * FROM messages WHERE state='pending' ORDER BY json_extract(metadata,'$.receivedDateTime'),id LIMIT ?",(args.limit,)).fetchall()
                return {"trust":"untrusted_email_data", "messages":[message_view(r) for r in rows]}
            if command == "items":
                return get_item(db,args.id) if args.id else list_items(db,args.query,args.type,args.owner,args.status)
            if command == "apply":
                return apply_batch(db,read_json(args.file),config["retain_raw_bodies_after_processing"])
            if command == "override":
                return apply_override(db,read_json(args.file))
            if command == "preference-set":
                preference = read_json(args.file)
                validate(preference,"preference")
                with db:
                    db.execute("INSERT INTO preferences VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data,created_at=excluded.created_at",
                               (preference["id"],dumps(preference),now()))
                return {"saved":preference["id"]}
            if command == "preferences":
                return [json.loads(r[0]) for r in db.execute("SELECT data FROM preferences")]
            if command == "revisions":
                return [dict(r) for r in db.execute("SELECT * FROM revisions WHERE item_id=? ORDER BY seq",(args.item_id,))]
            if command == "reviews":
                if args.resolve is not None:
                    if not args.reason:
                        raise OutlookError("validation", "Resolving review requires an explicit user reason.")
                    with db:
                        cursor = db.execute("UPDATE reviews SET resolved=1,reason=reason || ? WHERE id=? AND resolved=0",(" | User resolution: " + args.reason,args.resolve))
                        if not cursor.rowcount:
                            raise OutlookError("not_found", "Unresolved review not found.")
                return [dict(r) for r in db.execute("SELECT * FROM reviews WHERE resolved=0")]
            if command == "inbox-plan":
                return inbox_plan(db,config)
            if command == "digest":
                if args.since:
                    try:
                        datetime.fromisoformat(args.since.replace("Z","+00:00"))
                    except ValueError:
                        raise OutlookError("validation", "since must be an ISO timestamp.") from None
                report = digest(db,config,args.since)
                if args.save:
                    directory = Path(config["data_dir"]) / "reports"
                    directory.mkdir(exist_ok=True)
                    timestamped = directory / ("digest-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".md")
                    timestamped.write_text(report,encoding="utf-8")
                    temporary = directory / "latest.tmp"
                    temporary.write_text(report,encoding="utf-8")
                    temporary.replace(directory/"latest.md")
                return report
        finally:
            db.close()


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = run(args)
        print(result if isinstance(result,str) else dumps(result))
        return 0
    except OutlookError as error:
        print(dumps({"error":{"code":error.code,"message":str(error)}}),file=sys.stderr)
        return 3 if error.code in ("busy","stale_item","stale_message","batch_conflict") else 2
    except (sqlite3.Error,OSError,ValueError,TypeError,KeyError):
        print(dumps({"error":{"code":"local_error","message":"Local operation failed; inspect configuration or database integrity. Sensitive details suppressed."}}),file=sys.stderr)
        return 4
    except KeyboardInterrupt:
        print(dumps({"error":{"code":"interrupted","message":"Interrupted. Re-run to resume from the last committed checkpoint."}}),file=sys.stderr)
        return 130
