from datetime import date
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


def create_once(owner: UUID, record_id: UUID, record: Account | Transaction | Refund):
    table = TABLES[type(record)]
    values = record.model_dump()
    fields = ", ".join(values)
    bindings = ", ".join(f":{field}" for field in values)
    params = dict(values, owner=owner, record_id=record_id)
    try:
        with engine.begin() as db:
            db.execute(text(f"""
                INSERT INTO {table} (user_id, id, {fields})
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
def add_refund(record_id: UUID, refund: Refund, owner: Owner):
    return create_once(owner, record_id, refund)


def list_records(model, owner: UUID, limit: int, offset: int):
    collection = TABLES[model]
    fields = ", ".join(model.model_fields)
    if model is Refund:
        fields += ", received_paise, created_at"
    ordering = {"transactions": "posted_on DESC, id", "refunds": "created_at DESC, id"}
    with engine.connect() as db:
        return db.execute(text(f"""
            SELECT id, {fields} FROM {collection} WHERE user_id=:owner
            ORDER BY {ordering.get(collection, 'id')} LIMIT :limit OFFSET :offset
        """), {"owner": owner, "limit": limit, "offset": offset}).mappings().all()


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
        if confirmation.received_paise > expected:
            raise HTTPException(422, "Amount exceeds expected refund")
        db.execute(text("""
            UPDATE refunds SET received_paise=:amount WHERE id=:id AND user_id=:owner
        """), {"amount": confirmation.received_paise, "id": record_id, "owner": owner})
    return confirmation
