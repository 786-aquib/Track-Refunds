"""Generic alerts only. Never forward Gmail data to Expo."""
import asyncio
import hashlib
import logging

import httpx
from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException
from pydantic import Field
from sqlalchemy import text

from app.db import engine, settings
from app.ledger import Input, Owner

router = APIRouter(prefix="/api/v1/push")
log = logging.getLogger("uvicorn.error")


def enabled():
    return bool(settings.expo_access_token and settings.push_encryption_key)


def cipher():
    return Fernet(settings.push_encryption_key.get_secret_value())


class Device(Input):
    token: str = Field(pattern=r"^Expo(nent)?PushToken\[[A-Za-z0-9_-]{8,200}\]$")
    enabled: bool


@router.post("/device")
def register(body: Device, owner: Owner):
    token = body.token.encode()
    args = dict(d=hashlib.sha256(token).hexdigest(), u=owner)
    with engine.begin() as db:
        if body.enabled:
            if not enabled():
                raise HTTPException(503, "Remote alerts are unavailable.")
            if not db.scalar(text("SELECT true FROM gmail_links WHERE user_id=:u FOR KEY SHARE"), args):
                raise HTTPException(409, "Connect Gmail before enabling alerts.")
            db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:d))"), args)
            db.execute(text("DELETE FROM push_devices WHERE digest=:d AND user_id<>:u"), args)
            db.execute(text("""INSERT INTO push_devices VALUES (:d,:u,:t,now()+interval '30 days')
                ON CONFLICT(digest) DO UPDATE SET expires=excluded.expires,token=excluded.token"""),
                dict(**args, t=cipher().encrypt(token)))
        else:
            db.execute(text("DELETE FROM push_devices WHERE digest=:d AND user_id=:u"), args)
    return {"enabled": body.enabled}


def enqueue(db, owner):
    db.execute(text("""INSERT INTO push_jobs(digest)
        SELECT digest FROM push_devices d WHERE user_id=:u AND expires>now()
        AND NOT EXISTS (SELECT FROM push_jobs j WHERE j.digest=d.digest
        AND j.receipt IS NULL AND j.attempts=0)"""), dict(u=owner))


def deliver(receipts=False):
    with engine.begin() as db:
        rows = db.execute(text("""WITH batch AS (
            SELECT j.id,d.token FROM push_jobs j JOIN push_devices d USING(digest)
            WHERE due<=now() AND expires>now() AND (receipt IS NOT NULL)=:r
            ORDER BY due LIMIT 100 FOR UPDATE OF j SKIP LOCKED)
            UPDATE push_jobs j SET attempts=attempts+1,
            due=now()+interval '1 minute'*power(2,least(attempts,5))
            FROM batch b WHERE j.id=b.id RETURNING j.*,b.token"""), dict(r=receipts)).all()
    if not rows:
        return False
    if receipts:
        payload = {"ids": [r.receipt for r in rows]}
    else:
        payload = [dict(to=cipher().decrypt(bytes(r.token)).decode(), title="Backsy",
                        body="New refund activity. Open Backsy to review.", ttl=3600) for r in rows]
    response = httpx.post(
        "https://exp.host/--/api/v2/push/" + ("getReceipts" if receipts else "send"),
        headers={"Authorization": "Bearer " + settings.expo_access_token.get_secret_value()},
        json=payload, timeout=10)
    response.raise_for_status()
    results = response.json()["data"]
    with engine.begin() as db:
        for i, row in enumerate(rows):
            result = results.get(row.receipt, {}) if receipts else results[i]
            args = dict(id=row.id, d=row.digest)
            if result.get("details", {}).get("error") == "DeviceNotRegistered":
                db.execute(text("""DELETE FROM push_devices WHERE digest=:d
                    AND EXISTS(SELECT FROM push_jobs WHERE id=:id)"""), args)
            elif result.get("status") == "ok":
                if receipts:
                    db.execute(text("DELETE FROM push_jobs WHERE id=:id"), args)
                else:
                    db.execute(text("""UPDATE push_jobs SET receipt=:ticket,attempts=0,
                        due=now()+interval '15 minutes' WHERE id=:id"""), dict(**args,ticket=result["id"]))
            elif result.get("status") == "error":
                log.warning("Push provider rejected an alert")
    return len(rows) == 100


def cleanup():
    with engine.begin() as db:
        db.execute(text("DELETE FROM push_devices WHERE expires<=now()"))
        db.execute(text("""DELETE FROM push_jobs WHERE created<now()-interval '24 hours'
            OR (attempts>=6 AND due<=now())"""))


async def loop():
    while True:
        busy = False
        try:
            await asyncio.to_thread(cleanup)
            if enabled():
                for receipts in (True, False):
                    busy |= await asyncio.to_thread(deliver, receipts)
        except Exception:
            log.warning("Notification queue temporarily unavailable")
        await asyncio.sleep(1 if busy else 30)
