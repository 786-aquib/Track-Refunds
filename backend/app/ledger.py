from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.auth import current_user
from app.db import engine

router = APIRouter(prefix="/api/v1")
Owner = Annotated[UUID, Depends(current_user)]
Paise = Annotated[int, Field(strict=True, gt=0, le=9007199254740991)]
Label = Annotated[str, Field(min_length=1, max_length=120)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Profile(Input):
    display_name: Label


class Account(Input):
    institution: Label
    kind: Literal["bank", "credit_card"]
    last_four: str = Field(pattern=r"^[0-9]{4}$")


class Transaction(Input):
    account_id: UUID
    posted_on: date
    direction: Literal["credit", "debit"]
    amount_paise: Paise
    description: str = Field(min_length=1, max_length=512)
    reference: Label | None = None


class Refund(Input):
    initiated_on: date | None = None
    merchant: Label
    expected_paise: Paise
    expected_by: date | None = None
    account_id: UUID | None = None
    reference: Label | None = None


@router.put("/profile")
def save_profile(profile: Profile, owner: Owner):
    with engine.begin() as db:
        db.execute(text("""
            INSERT INTO profiles (user_id, display_name) VALUES (:owner, :name)
            ON CONFLICT (user_id) DO UPDATE SET display_name = excluded.display_name
        """), {"owner": owner, "name": profile.display_name})
    return profile


@router.get("/profile")
def profile(owner: Owner):
    with engine.connect() as db:
        name = db.scalar(text("SELECT display_name FROM profiles WHERE user_id=:owner"),
                         {"owner": owner})
    return {"display_name": name}


# Only these server-defined model fields and table names enter SQL identifiers.
TABLES = {Account: "accounts", Transaction: "transactions", Refund: "refunds"}


def create_once(owner: UUID, record_id: UUID, record: Account | Transaction | Refund, from_gmail=False):
    table = TABLES[type(record)]
    values = record.model_dump()
    fields = ", ".join(values)
    bindings = ", ".join(f":{field}" for field in values)
    params = dict(values, owner=owner, record_id=record_id)
    try:
        with engine.begin() as db:
            extra = ""
            if from_gmail and isinstance(record, Refund):
                from app import gmail
                from app.mail_reader import receipt_time
                encrypted = db.scalar(text("SELECT report FROM gmail_links WHERE user_id=:owner"), params)
                notices = gmail.recent(gmail.read(encrypted))["items"] if encrypted else []
                item = next((i for i in notices if i["id"] == str(record_id)
                             and i.get("supported") and i["kind"] == "refund"), None)
                if item:
                    params["received"] = receipt_time(item)
                    extra = ", gmail_received_at"
                    bindings += ", :received"
            db.execute(text(f"""
                INSERT INTO {table} (user_id, id, {fields}{extra})
                VALUES (:owner, :record_id, {bindings}) ON CONFLICT DO NOTHING
            """), params)
            saved = db.execute(text(f"""
                SELECT {fields} FROM {table} WHERE user_id=:owner AND id=:record_id
            """), params).mappings().one_or_none()
            if saved is None or dict(saved) != values:
                raise HTTPException(409, "Choose a new record ID for different data")
    except IntegrityError as exc:
        if exc.orig.sqlstate == "23503":
            raise HTTPException(404, "Account not found") from None
        raise
    return {"id": record_id, **values}


@router.put("/accounts/{record_id}")
def add_account(record_id: UUID, account: Account, owner: Owner):
    return create_once(owner, record_id, account)


@router.put("/transactions/{record_id}")
def add_transaction(record_id: UUID, transaction: Transaction, owner: Owner):
    return create_once(owner, record_id, transaction)


@router.put("/refunds/{record_id}")
def add_refund(record_id: UUID, refund: Refund, owner: Owner, from_gmail: bool = False):
    return create_once(owner, record_id, refund, from_gmail)


def list_records(model, owner: UUID, limit: int, offset: int, record_id: UUID | None = None):
    collection = TABLES[model]
    fields = ", ".join(model.model_fields)
    if model is Refund:
        fields += """, received_paise, created_at, gmail_received_at, milestones, manual_log, COALESCE((
            SELECT json_agg(json_build_object('bank_reference', c.bank_reference,
                'source', c.source, 'bank_email_match', EXISTS (
                    SELECT 1 FROM refund_activity a WHERE a.user_id=c.user_id AND a.refund_id=c.refund_id
                    AND a.reference='credit:' || c.bank_reference AND a.undone_at IS NULL
                    AND a.kind IN ('partial','completed') AND a.amount_paise=c.amount_paise
                    AND a.gmail_received_at=c.gmail_received_at AND c.source='Gmail'
                ), 'gmail_received_at', c.gmail_received_at, 'posted_on', c.posted_on, 'amount_paise', c.amount_paise) ORDER BY c.posted_on)
            FROM statement_credits c WHERE c.user_id=:owner AND c.refund_id=refunds.id
        ), '[]'::json) AS credits"""
    ordering = {"transactions": "posted_on DESC, id", "refunds": "created_at DESC, id"}
    with engine.connect() as db:
        return db.execute(text(f"""
            SELECT id, {fields} FROM {collection} WHERE user_id=:owner
            {"AND id=:rid" if record_id else ""}
            ORDER BY {ordering.get(collection, 'id')} LIMIT :limit OFFSET :offset
        """), {"owner": owner, "limit": limit, "offset": offset, "rid": record_id}).mappings().all()


@router.get("/accounts")
def list_accounts(owner: Owner, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    return list_records(Account, owner, limit, offset)


@router.get("/transactions")
def list_transactions(owner: Owner, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    return list_records(Transaction, owner, limit, offset)


@router.get("/refunds")
def list_refunds(owner: Owner, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    return list_records(Refund, owner, limit, offset)


class Confirmation(Input):
    received_paise: int = Field(strict=True, ge=0, le=9007199254740991)


@router.put("/refunds/{record_id}/confirmation")
def confirm_amount(record_id: UUID, confirmation: Confirmation, owner: Owner):
    """Record the total amount the user confirms, including earlier credits."""
    with engine.begin() as db:
        expected = db.scalar(text("""
            SELECT expected_paise FROM refunds WHERE id=:id AND user_id=:owner FOR UPDATE
        """), {"id": record_id, "owner": owner})
        if expected is None:
            raise HTTPException(404, "Refund not found")
        linked = db.scalar(text("""
            SELECT COALESCE(sum(amount_paise),0) FROM statement_credits
            WHERE user_id=:owner AND refund_id=:id
        """), {"id": record_id, "owner": owner})
        if confirmation.received_paise < linked:
            raise HTTPException(409, "Unlink the statement credit before reducing this amount.")
        if confirmation.received_paise > expected:
            raise HTTPException(422, "Amount exceeds expected refund")
        db.execute(text("""
            UPDATE refunds SET manual_log=CASE WHEN received_paise=:amount THEN manual_log ELSE
                manual_log || jsonb_build_array(jsonb_build_object('day', (now() AT TIME ZONE 'Asia/Kolkata')::date,
                     'delta', :amount-received_paise)) END, received_paise=:amount WHERE id=:id AND user_id=:owner
        """), {"amount": confirmation.received_paise, "id": record_id, "owner": owner})
    return confirmation


class StatementCredit(Input):
    # Allow round-tripping a listed credit. Only the activity query determines provenance.
    bank_email_match: bool | None = Field(default=None, exclude=True)
    # Allow round trips of read-only metadata. Only server-side Gmail paths set it.
    gmail_received_at: datetime | None = None
    source: Literal["Gmail", "Statement"] = "Statement"
    bank_reference: Label
    posted_on: date
    amount_paise: Paise
    prior_received: int = Field(strict=True, ge=0)
    linked: bool = Field(strict=True)


@router.put("/refunds/{record_id}/credit")
def set_credit(record_id: UUID, credit: StatementCredit, owner: Owner):
    """Link or unlink a single credit atomically. Repeated requests are safe."""
    with engine.begin() as db:
        return apply_credit(db,record_id,credit,owner)


def apply_credit(db,record_id,credit,owner, *, received=None):
    params = {"received": received, "owner": owner, "id": record_id, "ref": credit.bank_reference.upper(),"source":credit.source,
              "amount": credit.amount_paise, "posted": credit.posted_on}
    refund = db.execute(text("""
        SELECT expected_paise, received_paise FROM refunds
        WHERE user_id=:owner AND id=:id FOR UPDATE
    """), params).first()
    if refund is None:
        raise HTTPException(404, "Refund not found")
    existing = db.execute(text("""
        SELECT refund_id, amount_paise, posted_on FROM statement_credits
        WHERE user_id=:owner AND bank_reference=:ref
    """), params).first()
    if existing and tuple(existing) != (record_id, credit.amount_paise, credit.posted_on):
        raise HTTPException(409, "That bank reference is already linked to a different entry.")
    if bool(existing) != credit.linked:
        if refund.received_paise != credit.prior_received:
            raise HTTPException(409, "This balance changed. Refresh before reviewing again.")
        updated = refund.received_paise + (credit.amount_paise if credit.linked else -credit.amount_paise)
        if not 0 <= updated <= refund.expected_paise:
            raise HTTPException(409, "This credit exceeds the outstanding balance.")
        if credit.linked:
            result = db.execute(text("""
                INSERT INTO statement_credits (user_id, refund_id, bank_reference, posted_on, amount_paise, source, gmail_received_at)
                VALUES (:owner, :id, :ref, :posted, :amount, :source, :received)
                ON CONFLICT DO NOTHING RETURNING bank_reference
            """), params)
            if result.scalar() is None:
                raise HTTPException(409, "This credit was already used.")
        else:
            db.execute(text("""UPDATE refund_activity SET undone_at=now(), read_at=now()
                WHERE user_id=:owner AND refund_id=:id AND reference=('credit:' || :ref)
                AND undone_at IS NULL"""), params)
            db.execute(text("""
                DELETE FROM statement_credits
                WHERE user_id=:owner AND refund_id=:id AND bank_reference=:ref
            """), params)
        db.execute(text("""
            UPDATE refunds SET received_paise=:updated WHERE user_id=:owner AND id=:id
        """), {**params, "updated": updated})
    return {"linked": credit.linked}
