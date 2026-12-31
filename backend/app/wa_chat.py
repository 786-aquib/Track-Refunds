"""Private WhatsApp pilot. The sender comes only from signed Meta events."""
import hmac
import re
import secrets
from datetime import datetime
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from pydantic import Field
from sqlalchemy import text

from app.db import engine, settings
from app.ledger import Owner, Input

router = APIRouter(prefix="/api/v1/whatsapp")
SITE = "https://backsy-refunds.vercel.app/app?whatsapp=1"
WELCOME = ("Welcome to Backsy. Open this secure link, sign in or create an account, "
           "then choose Connect WhatsApp. Gmail is optional.\n" + SITE +
           "\nNever send passwords, OTPs, bank details or unredacted screenshots.")
HELP = ("Backsy • Try Pending, Overdue, Received, Status Amazon, Bank Amazon, "
        "Sync, or Draft Amazon. Forward redacted refund text or a screenshot for a preview. "
        "Stop disconnects WhatsApp. Support: aquibmahmood106@gmail.com")


def enabled():
    key = settings.whatsapp_link_key
    return bool(key and len(key.get_secret_value()) >= 32 and settings.whatsapp_test_sender
                and settings.whatsapp_access_token and settings.whatsapp_app_secret
                and settings.whatsapp_verify_token and settings.whatsapp_phone_id
                and settings.whatsapp_graph_version)


def digest(kind, value):
    return hmac.digest(settings.whatsapp_link_key.get_secret_value().encode(),
                       (kind + ":" + value).encode(), "sha256")


class Pair(Input):
    phone: str = Field(pattern=r"^[1-9][0-9]{7,14}$")
    consent: bool = False


def purge(db):
    db.execute(text("DELETE FROM whatsapp_links WHERE expires<=now()"))
    db.execute(text("DELETE FROM whatsapp_inbox WHERE expires<=now()"))


@router.get("/status")
def status(owner: Owner):
    with engine.begin() as db:
        purge(db)
        linked = db.scalar(text("SELECT expires FROM whatsapp_links WHERE user_id=:u AND linked_at IS NOT NULL"),
                           {"u": owner})
    return dict(available=enabled(), linked=bool(linked), expires=linked)


@router.post("/pair")
def pair(body: Pair, owner: Owner):
    if not enabled():
        raise HTTPException(503, "WhatsApp testing is not configured.")
    if not body.consent:
        raise HTTPException(400, "Confirm WhatsApp sharing first.")
    if not hmac.compare_digest(body.phone, settings.whatsapp_test_sender.get_secret_value()):
        raise HTTPException(403, "This number is outside the private pilot.")
    code = secrets.token_hex(8).upper()
    args = dict(u=owner, sender=digest("sender", body.phone), code=digest("code", code))
    with engine.begin() as db:
        purge(db)
        db.execute(text("""INSERT INTO profiles(user_id,display_name) VALUES (:u,'Backsy user')
            ON CONFLICT DO NOTHING"""), args)
        saved = db.scalar(text("""INSERT INTO whatsapp_links(user_id,sender_hash,code_hash,expires)
            VALUES (:u,:sender,:code,now()+interval '10 minutes')
            ON CONFLICT (user_id) DO UPDATE SET sender_hash=:sender,code_hash=:code,expires=excluded.expires
            WHERE whatsapp_links.linked_at IS NULL RETURNING user_id"""), args)
        if not saved:
            raise HTTPException(409, "Disconnect your current WhatsApp link first.")
    return {"code": code}


@router.post("/disconnect")
def disconnect(owner: Owner):
    with engine.begin() as db:
        db.execute(text("DELETE FROM whatsapp_links WHERE user_id=:u"), {"u": owner})
    return {"ok": True}


def cash(paise):
    return f"₹{Decimal(paise)/100:,.2f}"


def summary(db, owner, command):
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    args = dict(u=owner, today=today)
    if command in ("sync", "check again", "refresh"):
        queued = db.scalar(text("""UPDATE gmail_links SET next_scan=now()
            WHERE user_id=:u AND monitoring AND (synced_at IS NULL OR synced_at<now()-interval '2 minutes')
            RETURNING user_id"""), args)
        return ("Gmail scan queued. Ask for Pending again in a few minutes." if queued else
                "No new scan queued. Check recent scans and Gmail monitoring at " + SITE)
    if command in ("help", "hi", "menu", "hello", "start"):
        return HELP
    if command in ("gmail", "delete account", "privacy"):
        return "Manage Gmail, privacy or account deletion securely at " + SITE
    mode = "pending"
    if re.search(r"\b(overdue|late)\b", command):
        mode = "overdue"
    elif re.search(r"\b(received|paid|credited)\b", command):
        mode = "received"
    match = re.fullmatch(r"(status|bank|draft|complaint|where is my|did i receive my) (.{1,100})", command)
    amount = re.fullmatch(r"(?:did i receive|have i received|status|bank|check) (?:₹|inr|rs\.?)?\s*(\d{1,9}(?:,\d{2,3})*(?:\.\d{1,2})?)(?: refund)?", command)
    if amount and len(amount[1]) <= 15:
        mode = "amount"
        args["amount"] = int(Decimal(amount[1].replace(",", ""))*100)
    elif match:
        mode = "draft" if match[1] in ("complaint","draft") else "status"
        args["merchant"] = re.sub(r" refund$", "", match[2])
    elif mode == "pending" and not re.search(r"\b(pending|waiting|outstanding|balance|refunds|summary)\b", command):
        return HELP
    clause = {"pending": "received_paise<expected_paise",
              "overdue": "received_paise<expected_paise AND expected_by<:today",
              "received": "received_paise>0",
              "amount": "(expected_paise=:amount OR received_paise=:amount)",
              "status": "lower(trim(merchant))=:merchant",
              "draft": "lower(trim(merchant))=:merchant AND received_paise<expected_paise"}[mode]
    rows = db.execute(text(f"""SELECT merchant,expected_paise,received_paise,expected_by,
        count(*) OVER() AS total, sum(expected_paise-received_paise) OVER() AS outstanding,
        sum(received_paise) OVER() AS received,
        (SELECT coalesce(sum(c.amount_paise),0) FROM statement_credits c JOIN refund_activity a
         ON a.user_id=c.user_id AND a.refund_id=c.refund_id AND a.reference='credit:' || c.bank_reference
         AND a.undone_at IS NULL AND a.kind IN ('partial','completed') AND a.amount_paise=c.amount_paise
         AND a.gmail_received_at=c.gmail_received_at AND c.source='Gmail'
         WHERE c.user_id=:u AND c.refund_id=r.id) AS matched
        FROM refunds r WHERE user_id=:u AND {clause} ORDER BY created_at DESC,id LIMIT 5"""), args).all()
    if not rows:
        return "No matching saved refunds. Check Gmail sync or add a refund at " + SITE
    first = rows[0]
    if mode == "draft":
        if first.total != 1:
            return "Multiple open refunds. Select the right order at " + SITE
        return (f"Draft only • Hello, I’m following up on my refund. {cash(first.outstanding)} "
                "is still outstanding. Please confirm the credit date and provide a tracking reference.")
    title = (f"Received • {cash(first.received)}" if mode == "received" else
             f"{mode.title()} • {cash(first.outstanding)} outstanding")
    lines = [title + f" across {first.total} refunds"]
    for row in rows:
        name = re.sub(r"[^\w &'-]", "", row.merchant)[:50]
        due = f" • due {row.expected_by}" if row.expected_by and row.received_paise < row.expected_paise else ""
        lines.append(f"{name} • {cash(row.received_paise)} of {cash(row.expected_paise)} received{due}"
                     + (f" • bank email matched {cash(row.matched)}" if row.matched else " • no bank email match"))
    if first.total > 5:
        lines.append("Showing latest 5. See all at " + SITE)
    return "\n".join(lines)


def preview(body):
    from app.extract import local
    from pydantic import ValidationError
    try:
        draft = local({"text": body})["draft"]
    except (HTTPException, ValidationError):
        draft = None
    if (not draft or not draft.amount or not draft.merchant or not draft.reference
            or not re.fullmatch(r"[A-Za-z0-9 &'.-]{2,50}", draft.merchant)
            or not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", draft.amount)
            or not re.fullmatch(r"[\w/-]{3,60}", draft.reference)
            or re.fullmatch(r"\d{12,}", draft.reference)
            or re.search(r"\b(otp|failed|rejected|denied|cancelled|password|policy|not eligible)\b", body, re.I)):
        return "I couldn’t confirm a single merchant, amount and order. Nothing saved. Use " + SITE
    return (f"Preview only. Check this against your order. To record a pending refund, send:\n"
            f"TRACK {draft.amount} {draft.reference} {draft.merchant}\nThis cannot mark a bank credit.")


def track(db, owner, match):
    amount, ref, name = match.groups()
    paise = int(Decimal(amount)*100)
    if not paise or re.fullmatch(r"\d{12,}", ref):
        return "Use a positive amount and an order ID. Never send bank or card numbers."
    args = dict(u=owner, name=name.strip(), amount=paise, ref=ref.upper(), rid=uuid4())
    if not args["name"]:
        return HELP
    added = db.scalar(text("""INSERT INTO refunds(user_id,id,merchant,expected_paise,reference)
        SELECT :u,:rid,:name,:amount,:ref WHERE NOT EXISTS
        (SELECT 1 FROM refunds WHERE user_id=:u AND upper(trim(reference))=:ref)
        RETURNING id"""), args)
    return ("Tracked as pending. No bank credit confirmed." if added else
            "This order is already tracked. No duplicate added.")


def dispatch(sender, message_id, body, sent, image=False):
    command = " ".join(body.lower().split()).rstrip("?")
    hashed = digest("sender", sender)
    with engine.begin() as db:
        purge(db)
        db.execute(text("SELECT pg_advisory_xact_lock(:lock)"),
                   {"lock": int.from_bytes(hashed[:8], "big", signed=True)})
        if not db.scalar(text("""INSERT INTO whatsapp_inbox(event_hash) VALUES (:id)
                ON CONFLICT DO NOTHING RETURNING true"""), {"id":digest("event",message_id)}):
            return None
        link = db.execute(text("""SELECT user_id,linked_at FROM whatsapp_links
            WHERE sender_hash=:s AND linked_at IS NOT NULL AND expires>now() FOR UPDATE"""),
            {"s":hashed}).first()
        if link and sent < int(link.linked_at.timestamp()):
            return None
        if not image and command in ("stop","disconnect","unlink"):
            db.execute(text("DELETE FROM whatsapp_links WHERE sender_hash=:s"), {"s":hashed})
            return "WhatsApp disconnected. Your saved refunds and Gmail settings are unchanged."
        if not link:
            code = re.fullmatch(r"link ([a-f0-9]{16})", command) if not image else None
            if not code:
                return WELCOME
            linked = db.scalar(text("""UPDATE whatsapp_links SET linked_at=now(),
                code_hash=NULL,expires=now()+interval '7 days'
                WHERE sender_hash=:s AND code_hash=:c AND linked_at IS NULL AND expires>now()
                RETURNING user_id"""), {"s":hashed,"c":digest("code",code[1].upper())})
            return ("Connected for 7 days. " + HELP if linked else
                    "Code invalid or expired. Request a fresh code at " + SITE)
        if not image and re.match(r"^(?:did i receive|have i received|status|bank|check) ", command):
            return summary(db, link.user_id, command)
        if image or re.search(r"(₹|\binr\b|\brs\.?)", command):
            return preview(body)
        add = re.fullmatch(r"track (\d{1,9}(?:\.\d{1,2})?) ([\w/-]{3,60}) ([A-Za-z0-9 &'.-]{2,50})",
                           body.strip(), re.I)
        if add:
            return track(db, link.user_id, add)
        return summary(db, link.user_id, command)


def connected(sender):
    with engine.connect() as db:
        return bool(db.scalar(text("""SELECT 1 FROM whatsapp_links
            WHERE sender_hash=:s AND linked_at IS NOT NULL AND expires>now()"""),
            {"s":digest("sender",sender)}))


def retry(mid):
    with engine.begin() as db:
        db.execute(text("DELETE FROM whatsapp_inbox WHERE event_hash=:h"),
                   {"h":digest("event",mid)})
