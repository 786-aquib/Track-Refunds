"""Preview and approve mailbox credits against saved refunds or unsaved notices."""

import json
import re
from datetime import date, datetime
from decimal import Decimal
from time import time
from types import SimpleNamespace
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Response
from pydantic import Field
from sqlalchemy import text

from app import gmail, ledger, reconcile
from app.mail_reader import receipt_time, API, DAYS, content

router = APIRouter(prefix="/api/v1/gmail")
stale = "The evidence or balance changed. Refresh and review again."


def amount(item):
    return int(Decimal(item["amount"]) * 100)


def key(merchant, ref):
    return (merchant.strip().casefold(), (ref or "").strip().casefold())


def preview(owner, response):
    report = gmail.status(owner, response)
    items = report.get("items", [])
    if not any(i["kind"] == "credit" for i in items):
        return []
    with ledger.engine.connect() as db:
        saved = db.execute(
            text(
                "SELECT id,merchant,reference,received_paise,expected_paise FROM refunds WHERE user_id=:u"
            ),
            dict(u=owner),
        ).all()
        used = set(
            db.scalars(
                text("SELECT bank_reference FROM statement_credits WHERE user_id=:u"),
                dict(u=owner),
            )
        )
    known = {key(r.merchant, r.reference) for r in saved if r.reference}
    ids = {str(r.id) for r in saved}
    drafts = []
    entries = []
    for i in items:
        if i["kind"] == "refund":
            if i["id"] in ids or (
                i["reference"] and key(i["merchant"], i["reference"]) in known
            ):
                continue
            drafts.append(
                SimpleNamespace(
                    id=UUID(i["id"]),
                    merchant=i["merchant"],
                    reference=i["reference"],
                    balance=amount(i),
                    initiated_on=i["start"],
                )
            )
        elif i["reference"].upper() not in used:
            entries.append(
                dict(
                    id=i["id"],
                    description=i["merchant"],
                    order=i.get("order", ""),
                    bank_reference=i["reference"],
                    amount_paise=amount(i),
                    posted_on=i["date"],
                )
            )
    if not entries:
        return []
    ranked = reconcile.match({"entries": entries}, owner, drafts)["entries"]
    for entry in ranked:
        matches = entry["matches"]
        for m in matches:
            m["strong"] = (
                len(matches) == 1
                and m["score"] >= 83
                and sum(x["bank_reference"] == entry["bank_reference"] for x in entries)
                == 1
            )
    return ranked


@router.get("/matches")
def matches(owner: ledger.Owner, response: Response):
    return preview(owner, response)


class Approval(ledger.Input):
    refund_id: UUID
    new: bool
    prior_received: int = Field(ge=0, strict=True)
    credits: list[UUID] = Field(min_length=1, max_length=100)


@router.post("/approve")
def approve(body: Approval, owner: ledger.Owner, response: Response):
    rid = str(body.refund_id)
    chosen = {str(i) for i in body.credits}
    valid = {
        e["id"]
        for e in preview(owner, response)
        if any(m["id"] == rid for m in e["matches"])
    }
    if not chosen <= valid or len(chosen) != len(body.credits):
        raise HTTPException(409, stale)
    args = dict(u=owner, id=body.refund_id)
    with ledger.engine.begin() as db:
        data = db.scalar(
            text("SELECT report FROM gmail_links WHERE user_id=:u FOR UPDATE"),
            dict(u=owner),
        )
        items = {i["id"]: i for i in gmail.recent(gmail.read(data))["items"]} if data else {}
        if not chosen <= items.keys():
            raise HTTPException(409, stale)
        if body.new:
            notice = items.get(rid)
            if not notice or notice["kind"] != "refund":
                raise HTTPException(409, stale)
            created = db.scalar(
                text("""INSERT INTO refunds(user_id,id,merchant,reference,expected_paise,expected_by,initiated_on,gmail_received_at)
               SELECT :u,:id,:merchant,:ref,:amt,:due,:start,:received WHERE NOT EXISTS
               (SELECT 1 FROM refunds WHERE user_id=:u AND lower(merchant)=lower(:merchant) AND lower(reference)=lower(:ref))
               ON CONFLICT DO NOTHING RETURNING id"""),
                dict(
                    **args,
                    merchant=notice["merchant"],
                    ref=notice["reference"] or None,
                    amt=amount(notice),
                    received=receipt_time(notice),
                    due=date.fromisoformat(notice["due"]) if notice["due"] else None,
                    start=date.fromisoformat(notice["start"]),
                ),
            )
            if not created:
                raise HTTPException(409, stale)
        prior = db.scalar(
            text(
                "SELECT received_paise FROM refunds WHERE user_id=:u AND id=:id FOR UPDATE"
            ),
            args,
        )
        if prior != body.prior_received:
            raise HTTPException(409, stale)
        for cid in sorted(chosen):
            i = items[cid]
            if db.scalar(
                text(
                    "SELECT 1 FROM statement_credits WHERE user_id=:u AND bank_reference=:ref"
                ),
                dict(u=owner, ref=i["reference"].upper()),
            ):
                raise HTTPException(409, stale)
            credit = ledger.StatementCredit(
                source="Gmail",
                bank_reference=i["reference"],
                posted_on=i["date"],
                amount_paise=amount(i),
                prior_received=prior,
                linked=True,
            )
            ledger.apply_credit(db, body.refund_id, credit, owner, received=receipt_time(i))
            prior += credit.amount_paise
    return {"received_paise": prior}


# Only search for a specific order when the user asks from refund details.
def history(client, reference, merchant, until):
    now = int(time())
    messages = (
        client.get(
            API + "/messages",
            params={
                "q": f'after:{now - DAYS} -in:sent -in:drafts "{reference}"',
                "maxResults": 25,
                "fields": "messages(id)",
            },
        )
        .raise_for_status()
        .json()
    )
    events = {}
    for row in messages.get("messages", []):
        raw = (
            client.get(
                API + "/messages/" + row["id"],
                params={"format": "full", "fields": "internalDate,payload"},
            )
            .raise_for_status()
            .json()
        )
        stamp = int(raw["internalDate"]) // 1000
        day = datetime.fromtimestamp(stamp, ZoneInfo("Asia/Kolkata")).date()
        if not now - DAYS <= stamp <= now or (until and day > until):
            continue
        payload = raw["payload"]
        headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
        body = headers.get("subject", "") + " " + content(payload)
        if not re.search(
            r"(?<![\w/-])" + re.escape(reference) + r"(?![\w/-])", body, re.I
        ):
            continue
        if not re.search(
            r"\b" + re.escape(merchant) + r"\b",
            body + " " + headers.get("from", ""),
            re.I,
        ):
            continue
        if re.search(
            r"\b(otp|failed|declined|cancelled|not|unsuccessful)\b", body, re.I
        ):
            continue
        for label, pattern in [
            (
                "Payment successful",
                r"payment (?:was |is )?(?:successful|received|confirmed)",
            ),
            (
                "Order confirmed",
                r"order (?:was |is )?(?:confirmed|placed|confirmation)",
            ),
            (
                "Return requested",
                r"return (?:request (?:received|accepted|submitted)|requested|initiated)",
            ),
        ]:
            if re.search(r"\b" + pattern + r"\b", body, re.I):
                events[label] = min(events.get(label, str(day)), str(day))
    return events


class HistoryRequest(ledger.Input):
    confirm: dict[str, str] | None = None


@router.post("/history/{rid}")
def lookup(rid: UUID, body: HistoryRequest, owner: ledger.Owner, response: Response):
    response.headers["Cache-Control"] = "no-store"
    args = dict(u=owner, id=rid)
    with ledger.engine.connect() as db:
        row = db.execute(
            text("""SELECT r.reference,r.merchant,r.initiated_on,g.secret,g.connection_id FROM refunds r
          JOIN gmail_links g ON r.user_id=g.user_id WHERE r.user_id=:u AND r.id=:id"""),
            args,
        ).first()
    if not row or not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9/-]{4,99}", row.reference or ""
    ):
        raise HTTPException(
            400, "Connect Gmail and use a valid order ID for this lookup."
        )
    try:
        with gmail.oauth() as client:
            client.refresh_token(
                gmail.TOKEN, refresh_token=gmail.read(row.secret)["refresh"]
            )
            events = history(client, row.reference, row.merchant, row.initiated_on)
    except Exception:
        raise HTTPException(
            502, "Could not check this order in Gmail. Retry or reconnect."
        ) from None
    if body.confirm is not None:
        if not events or events != body.confirm:
            raise HTTPException(409, stale)
        with ledger.engine.begin() as db:
            if not db.execute(
                text("""UPDATE refunds SET milestones=milestones || CAST(:events AS jsonb)
              WHERE id=:id AND user_id=:u AND EXISTS(SELECT 1 FROM gmail_links WHERE user_id=:u AND connection_id=:conn)"""),
                dict(**args, events=json.dumps(events), conn=row.connection_id),
            ).rowcount:
                raise HTTPException(409, stale)
    return events
