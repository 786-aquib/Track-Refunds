"""Apply only exact, opted-in Gmail evidence inside the scan transaction."""
from collections import Counter
from datetime import date, datetime, timezone
from decimal import Decimal
import re
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import text

from app import ledger

router = APIRouter(prefix="/api/v1/gmail")

# Exact domains only. Never promote a new sender based on a similarity score.
STORES = {"amazon.in": "amazon", "flipkart.com": "flipkart", "myntra.com": "myntra"}
BANKS = {"hdfcbank.com", "icicibank.com", "axisbank.com", "sbi.co.in"}


def authenticated_sender(headers, domain):
    # Only the first receiver authentication result is relevant. Fail closed.
    values = [h["value"] for h in headers if h["name"].lower() == "authentication-results"]
    if len(values) != 1 or not re.match(r"^\s*mx\.google\.com\s*;", values[0], re.I):
        return False
    if sum(h["name"].lower() == "from" for h in headers) != 1:
        return False
    if not re.search(r";\s*dmarc=pass\b[^;]*\bheader\.from=" + re.escape(domain)
                     + r"(?=[;\s]|$)", values[0], re.I):
        return False
    return True


def eligible_message(headers, body, domain, merchant, credit):
    from app import mail_jobs, refund_evidence
    if mail_jobs.enabled():
        body=re.sub(r"(?i)\b(?:please )?do not reply[.!]?\s*$","",body)
    if refund_evidence.FUTURE.search(body) or not authenticated_sender(headers, domain):
        return False
    if re.search(r"\b(?:forwarded message|original message)\b|^\s*(?:re|fwd?):", body, re.I):
        return False
    if not merchant or not domain.isascii():
        return False
    if re.search(r"\b(?:failed|cancelled|declined|not|pending|unsuccessful|rejected|debited|requested|reversed)\b", body, re.I):
        return False
    amounts = re.findall(r"(?:₹|\bINR|\bRs\.?)\s*(\d[\d,]*(?:\.\d{1,2})?)", body, re.I)
    if len({a.replace(",", "") for a in amounts}) != 1:
        contextual=refund_evidence.amounts(body) if mail_jobs.enabled() and not credit else None
        if not contextual or contextual['currency']!='INR' or not contextual['purchase_minor']:
            return False
    ids = re.findall(r"\border\s*(?:id|number|no\.?)?\s*[:#-]?\s*#?((?=[\w/-]*\d)[\w/-]{4,100})", body, re.I)
    if len({v.upper() for v in ids}) != 1:
        return False
    if credit:
        return (domain in BANKS
                and bool(re.search(r"\b(?:UTR|RRN|ARN)\b", body, re.I)) and (mail_jobs.enabled() or merchant.casefold() in STORES.values())
                and bool(re.search(r"\brefund\b", body, re.I))
                and bool(re.search(r"(?:₹|\bINR|\bRs\.?)\s*[\d,.]+\s+(?:(?:has been|was|is) )?credited\b", body, re.I))
                and len(re.findall(r"\b(?:UTR|RRN|ARN|ref(?:erence)?|txn)\b", body, re.I)) == 1)
    action = re.search(r"\b(?:issued|initiated|processed)\b", body, re.I)
    if mail_jobs.enabled() and not action:
        action = re.search(r"\brefunded\b", body, re.I)
    return STORES.get(domain) == merchant.casefold() and bool(action)


def apply(db, owner, items, since, *, require_origin=False):
    if not since:
        return 0
    applied = 0
    # A partial scan can hide conflicting notices. Caller waits for the last page.
    orders = Counter(i.get("order") for i in items if i["kind"] == "refund")
    refs = Counter(i["reference"].upper() for i in items if i["kind"] == "credit")
    rows = sorted(items, key=lambda i: (i["kind"] == "credit", i["timestamp"], i["id"]))
    for i in rows:
        order = i.get("order", "").upper()
        if not i.get("supported") or not i.get("auto_safe") or i["timestamp"] <= since.timestamp():
            continue
        if not re.fullmatch(r"[A-Z0-9/-]{6,100}", order) or orders[order] > 1:
            continue
        create = i["kind"] == "refund"
        ref = i["reference"].upper()
        if not create and (refs[ref] != 1 or ref == order or not re.fullmatch(r"[A-Z0-9/-]{8,100}", ref)):
            continue
        key = "order:" + order if create else "credit:" + ref
        params = dict(u=owner, key=key, order=order, ref=ref, merchant=i["merchant"],
                      received=datetime.fromtimestamp(i["received_at_ms"] / 1000, timezone.utc),
                      amt=int(Decimal(i["amount"]) * 100), day=date.fromisoformat(i["date"]))
        if db.scalar(text("SELECT 1 FROM refund_activity WHERE user_id=:u AND reference=:key"), params):
            continue  # Includes undone entries, so a rescan cannot reverse an undo.
        matches = db.execute(text("""SELECT id,merchant,expected_paise,received_paise,
            initiated_on,manual_log FROM refunds WHERE user_id=:u AND upper(trim(reference))=:order
            FOR UPDATE"""), params).all()
        if create:
            if matches or ref != order or i["start"] > i["date"]:
                continue
            params.update(rid=UUID(i["id"]), start=date.fromisoformat(i["start"]),
                          due=date.fromisoformat(i["due"]) if i.get("due") else None,
                          kind="created", balance=params["amt"])
            if not db.scalar(text("""INSERT INTO refunds
                (id,user_id,merchant,reference,expected_paise,initiated_on,expected_by,gmail_received_at)
                VALUES (:rid,:u,:merchant,:order,:amt,:start,:due,:received)
                ON CONFLICT DO NOTHING RETURNING id"""), params):
                continue
        else:
            if len(matches) != 1:
                continue
            row = matches[0]
            if require_origin and not db.scalar(text("""SELECT 1 FROM refund_activity
                    WHERE user_id=:u AND refund_id=:rid AND kind='created' AND reference=:origin
                      AND undone_at IS NULL AND gmail_received_at<=:received"""),
                    dict(**params,rid=row.id,origin="order:"+order)):
                continue
            balance = row.expected_paise - row.received_paise - params["amt"]
            if (row.merchant.casefold() != i["merchant"].casefold() or not row.initiated_on
                    or row.initiated_on > params["day"] or row.manual_log or balance < 0):
                continue
            if db.scalar(text("""SELECT 1 FROM statement_credits
                    WHERE user_id=:u AND bank_reference=:ref"""), params):
                continue
            # Exclude manual totals even from legacy records without a manual log.
            linked = db.scalar(text("""SELECT coalesce(sum(amount_paise),0) FROM statement_credits
                WHERE user_id=:u AND refund_id=:rid"""), dict(u=owner, rid=row.id))
            if linked != row.received_paise:
                continue
            ledger.apply_credit(db, row.id, ledger.StatementCredit(
                source="Gmail", bank_reference=ref, posted_on=params["day"],
                amount_paise=params["amt"], prior_received=row.received_paise, linked=True), owner, received=params["received"])
            params.update(rid=row.id, kind="partial" if balance else "completed", balance=balance)
        db.execute(text("""INSERT INTO refund_activity
            (user_id,refund_id,kind,merchant,reference,amount_paise,posted_on,balance_paise,gmail_received_at)
            VALUES (:u,:rid,:kind,:merchant,:key,:amt,:day,:balance,:received)"""), params)
        applied += 1
    return applied


class Preference(ledger.Input):
    enabled: bool


@router.post("/automation")
def preference(body: Preference, owner: ledger.Owner):
    with ledger.engine.begin() as db:
        result = db.execute(text("""UPDATE gmail_links SET automate_after =
            CASE WHEN :enabled THEN coalesce(automate_after,clock_timestamp()) ELSE NULL END
            WHERE user_id=:u"""), dict(enabled=body.enabled, u=owner))
        if not result.rowcount:
            raise HTTPException(409, "Connect Gmail first.")
        if not body.enabled:
            from app.mail_jobs import clear
            clear(db,owner)
    return {"enabled": body.enabled}


@router.get("/activity")
def activity(owner: ledger.Owner, response: Response, offset: int = Query(0, ge=0)):
    response.headers["Cache-Control"] = "no-store"
    with ledger.engine.connect() as db:
        return db.execute(text("""SELECT id,refund_id,kind,merchant,amount_paise,
            balance_paise,created_at,gmail_received_at,read_at,undone_at FROM refund_activity
            WHERE user_id=:u ORDER BY created_at DESC,id LIMIT 20 OFFSET :offset"""),
            dict(u=owner, offset=offset)).mappings().all()


@router.post("/activity/{event_id}/read")
def mark_read(event_id: UUID, owner: ledger.Owner):
    with ledger.engine.begin() as db:
        db.execute(text("""UPDATE refund_activity SET read_at=coalesce(read_at,now())
            WHERE id=:id AND user_id=:u"""), dict(id=event_id, u=owner))
    return {"ok": True}


@router.post("/activity/{event_id}/undo")
def undo(event_id: UUID, owner: ledger.Owner):
    args = dict(u=owner, id=event_id)
    with ledger.engine.begin() as db:
        # Match the ledger lock order: refund first, then activity.
        row = db.execute(text("""SELECT * FROM refunds WHERE user_id=:u AND id=(
            SELECT refund_id FROM refund_activity WHERE user_id=:u AND id=:id)
            FOR UPDATE"""), args).first()
        event = db.execute(text("""SELECT * FROM refund_activity
            WHERE user_id=:u AND id=:id FOR UPDATE"""), args).first()
        if not event:
            raise HTTPException(404, "Activity not found.")
        if event.undone_at:
            return {"ok": True}
        if not row:
            raise HTTPException(409, "This refund is no longer available.")
        if event.kind == "created":
            if row.received_paise or row.manual_log or row.milestones or row.expected_paise != event.amount_paise:
                raise HTTPException(409, "Undo linked credits first. Edited refunds need manual review.")
            db.execute(text("DELETE FROM refunds WHERE user_id=:u AND id=:rid"),
                       dict(u=owner, rid=row.id))
        else:
            ledger.apply_credit(db, row.id, ledger.StatementCredit(
                source="Gmail", bank_reference=event.reference.split(":",1)[1],
                posted_on=event.posted_on, amount_paise=event.amount_paise,
                prior_received=row.received_paise, linked=False), owner)
        db.execute(text("""UPDATE refund_activity SET undone_at=now(),read_at=now()
            WHERE id=:id AND user_id=:u"""), args)
    return {"ok": True}
