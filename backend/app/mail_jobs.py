"""Opted-in reconciliation. The link lock owns the job, evidence and ledger transaction."""

import asyncio
from datetime import datetime, timezone
from hashlib import sha256
import logging
import os
from sqlalchemy import text
from app import automation, push

log = logging.getLogger(__name__)


def enabled():
    return os.getenv("GMAIL_V13") == "1"


def clear(db, owner):
    for table in ("mail_jobs", "mail_events"):
        db.execute(text(f"DELETE FROM {table} WHERE user_id=:u"), dict(u=owner))


def enqueue(db, link, events, seal, complete):
    args = dict(u=link.user_id)
    if not link.automate_after:
        return
    for event in events:
        received = datetime.fromtimestamp(event["received_at_ms"] / 1000, timezone.utc)
        if received <= link.automate_after:
            continue
        item = dict(event)
        source = item.pop("source_id")
        digest = sha256(link.connection_id.bytes + source.encode()).digest()
        db.execute(
            text("""INSERT INTO mail_events(user_id,source_hash,received_at,payload)
            VALUES (:u,:k,:received,:payload) ON CONFLICT DO NOTHING"""),
            dict(**args, k=digest, received=received, payload=seal(item)),
        )
    if events:
        db.execute(
            text("""INSERT INTO mail_jobs(user_id,available_at)
            SELECT :u,CASE WHEN :complete THEN now() ELSE now()+interval '30 seconds' END
            WHERE EXISTS (SELECT 1 FROM mail_events WHERE user_id=:u)
            ON CONFLICT (user_id) DO NOTHING"""),
            dict(**args, complete=complete),
        )
    elif complete:
        db.execute(
            text("""UPDATE mail_jobs SET available_at=now()
            WHERE user_id=:u AND attempts=0 AND available_at>now()"""),
            args,
        )


def reconcile(db, owner, since, read):
    rows = db.execute(
        text("""SELECT payload FROM mail_events WHERE user_id=:u
        AND received_at>:since AND received_at>=now()-interval '30 days'
        ORDER BY received_at,source_hash"""),
        dict(u=owner, since=since),
    )
    unique = {}
    for row in rows:
        event = read(row.payload)
        if (
            not event.get("auto_safe")
            or not event.get("supported")
            or event.get("currency") != "INR"
        ):
            continue
        key = tuple(
            event[k] for k in ("kind", "order", "reference", "merchant", "amount")
        )
        unique.setdefault((event.get("sender"), *key), event)
    # Deny credits for a different order identity, including a manually created
    # ledger row with an otherwise identical reference.
    eligible = []
    notices = {
        (i["order"], i["merchant"].casefold()): i
        for i in unique.values()
        if i["kind"] == "refund"
    }
    for i in unique.values():
        if i["kind"] == "credit":
            notice = notices.get((i["order"], i["merchant"].casefold()))
            if notice and i["received_at_ms"] < notice["received_at_ms"]:
                continue
            if not notice and not db.scalar(
                text("""SELECT 1 FROM refund_activity
                WHERE user_id=:u AND reference=:key AND undone_at IS NULL"""),
                dict(u=owner, key="order:" + i["order"]),
            ):
                continue
        eligible.append(i)
    return automation.apply(db, owner, eligible, since, require_origin=True)


def take_one(engine, read):
    with engine.begin() as db:
        # Always acquire the link first, as do scan, clear, disable and disconnect.
        link = db.execute(
            text("""SELECT g.user_id,g.automate_after,g.report,j.attempts
            FROM gmail_links g JOIN mail_jobs j USING(user_id)
            WHERE j.attempts<6 AND j.available_at<=now()
              AND (g.lease_until IS NULL OR g.lease_until<=now())
            ORDER BY j.available_at FOR UPDATE OF g SKIP LOCKED LIMIT 1""")
        ).first()
        if not link:
            return False
        args = dict(u=link.user_id)
        try:
            with db.begin_nested():
                if link.automate_after and link.report:
                    if read(link.report).get("more"):
                        db.execute(
                            text(
                                "UPDATE mail_jobs SET available_at=now()+interval '30 seconds' WHERE user_id=:u"
                            ),
                            args,
                        )
                        return True
                    if reconcile(db, link.user_id, link.automate_after, read):
                        push.enqueue(db, link.user_id)
                db.execute(text("DELETE FROM mail_jobs WHERE user_id=:u"), args)
        except Exception as error:
            db.execute(
                text("""UPDATE mail_jobs SET attempts=attempts+1,
                available_at=now()+interval '30 seconds' * :delay WHERE user_id=:u"""),
                dict(**args, delay=2**link.attempts),
            )
            log.warning("Gmail job deferred (%s)", type(error).__name__)
    return True


async def loop(engine, read):
    while True:
        try:
            if await asyncio.to_thread(take_one, engine, read):
                continue
        except Exception as error:
            log.warning("Gmail queue unavailable (%s)", type(error).__name__)
        await asyncio.sleep(10)
