"""Owner-scoped, read-only recovery packets. No mail sending or mailbox access."""

import base64
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, HTTPException, Response
from app import ledger
from app.db import settings
from app.evidence import render_pdf

router = APIRouter(prefix="/api/v1/recovery")
IST = ZoneInfo("Asia/Kolkata")


def money(paise):
    whole, part = divmod(abs(paise), 100)
    return ("-" if paise < 0 else "") + f"INR {whole:,}.{part:02}"


def sample(today):
    return dict(
        merchant="Sample Store",
        reference="DEMO-402",
        expected_paise=249900,
        received_paise=100000,
        initiated_on=today - timedelta(days=15),
        expected_by=today - timedelta(days=8),
        milestones={
            "Payment successful": str(today - timedelta(days=21)),
            "Return requested": str(today - timedelta(days=17)),
        },
        credits=[
            dict(
                posted_on=str(today - timedelta(days=10)),
                bank_reference="DEMO-0012",
                amount_paise=100000,
                source="Statement",
            )
        ],
        manual_log=[],
    )


def packet(r, today, demo=False):
    due = r["expected_by"]
    total = r["expected_paise"]
    received = r["received_paise"]
    balance = total - received
    if not due or today <= due or balance <= 0:
        raise HTTPException(
            409, "Only overdue refunds with an open balance can be followed up."
        )
    days = (today - due).days
    merchant = " ".join(r["merchant"].split())
    ref = " ".join((r["reference"] or "").split())
    events = []

    def add(day, label, detail):
        events.append(dict(day=str(day) if day else "", label=label, detail=detail))

    for label, day in r["milestones"].items():
        add(day, label, "Gmail message date")
    if r["initiated_on"]:
        add(r["initiated_on"], "Refund notice", money(total))
    else:
        add(r["created_at"].astimezone(IST).date(), "Added to tracker", money(total))
    add(due, "Expected by", "Recorded deadline")
    other = received
    for c in r["credits"]:
        value = c["amount_paise"]
        other -= value
        bank = c["bank_reference"]
        suffix = " ending " + bank[-4:] if len(bank) > 4 else ""
        add(
            c["posted_on"],
            "Credit confirmed",
            money(value) + " / " + (c["source"] or "Linked credit") + suffix,
        )
    for m in r["manual_log"]:
        other -= m["delta"]
        add(m["day"], "Manual adjustment", money(m["delta"]))
    if other:
        add(None, "Earlier confirmation", money(other))
    events.sort(key=lambda e: e["day"])
    reference = f" (reference {ref})" if ref else ""
    subject = (
        ("SAMPLE / " if demo else "")
        + "Refund follow-up"
        + (f" / {ref}" if ref else f" / {merchant}")
    )
    intro = f"Hello {merchant} support,\n\nI expected a refund of {money(total)}{reference} by {due:%d %b %Y}. "
    if received:
        intro += f"My records show {money(received)} received, leaving {money(balance)} outstanding."
    else:
        intro += "I have not been able to confirm a credit in my records."
    ask = "Please check the remaining balance and confirm when I can expect the credit. If already processed, please share the processing date and bank trace reference."
    if days >= 7:
        ask += " Please escalate this to your refunds team and provide a case number."
    data = dict(
        demo=demo,
        as_of=str(today),
        merchant=merchant,
        reference=ref,
        expected=total,
        received=received,
        balance=balance,
        days=days,
        due=str(due),
        events=events,
        subject=subject,
        intro=intro,
        ask=ask,
    )
    data["version"] = hashlib.sha256(
        json.dumps(data, sort_keys=True).encode()
    ).hexdigest()
    return data


def load(rid, owner, response):
    response.headers["Cache-Control"] = "private, no-store"
    today = datetime.now(IST).date()
    if rid == "sample":
        return packet(sample(today), today, True)
    try:
        identity = UUID(rid)
    except ValueError:
        raise HTTPException(404, "Refund not found") from None
    rows = ledger.list_records(ledger.Refund, owner, 1, 0, identity)
    if not rows:
        raise HTTPException(404, "Refund not found")
    return packet(rows[0], today)


def wording(partial, escalate):
    if not settings.google_api_key:
        return None
    scenario = ("partial refund" if partial else "unconfirmed refund") + (
        ", overdue by at least a week" if escalate else ", recently overdue"
    )
    instructions = (
        "Write only a short polite request paragraph for a merchant about a "
        + scenario
        + ". Ask for the expected credit date and bank trace reference if processed. "
        + (
            "Ask to escalate to the refunds team and provide a case number. "
            if escalate
            else ""
        )
        + "Use plain English. Only questions and requests. No claims, names, greeting, signature, numbers, links, amounts, placeholders or legal advice."
    )
    try:
        res = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent",
            headers={"x-goog-api-key": settings.google_api_key.get_secret_value()},
            json={"contents": [{"role": "user", "parts": [{"text": instructions}]}]},
            timeout=16,
        )
        res.raise_for_status()
        raw = res.json()["candidates"][0]["content"]["parts"][0]["text"]
        answer = " ".join(raw.split())
        if (
            40 <= len(answer) <= 550
            and re.fullmatch(r"[A-Za-z ,.'’?!-]+", answer)
            and not re.search(
                r"\b(otp|password|pin|login|card|transfer|click|fee|legal|lawsuit|pay|penalty|guarantee)\b",
                answer,
                re.I,
            )
            and re.search("reference|trace", answer, re.I)
        ):
            return answer
    except (
        httpx.HTTPError,
        ValueError,
        IndexError,
        KeyError,
        AttributeError,
        TypeError,
    ):
        pass
    return None


@router.get("/{rid}")
def preview(rid: str, owner: ledger.Owner, response: Response):
    return load(rid, owner, response)


class Action(ledger.Input):
    version: str


@router.post("/{rid}/{action}")
def prepare(
    rid: str, action: str, body: Action, owner: ledger.Owner, response: Response
):
    data = load(rid, owner, response)
    if data["version"] != body.version:
        raise HTTPException(
            409, "The refund has changed. Reopen the assistant for current figures."
        )
    if action == "rewrite":
        return {"ask": wording(bool(data["received"]), data["days"] >= 7)}
    if action == "pdf":
        return {"pdf": base64.b64encode(render_pdf(data)).decode()}
    if action == "check":
        return {"ok": True}
    raise HTTPException(404, "Unknown recovery action")
