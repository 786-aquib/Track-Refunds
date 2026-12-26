"""Authenticated, review-only matching. Raw documents never enter graph state."""

import base64
import json
import re
import sys
import subprocess
import logging
from functools import lru_cache
from pathlib import Path
from time import monotonic
from datetime import date
from typing import TypedDict
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from pgvector import Vector
from sqlalchemy import text
from pydantic import Field
from app import ledger, catalogue
from app.db import settings
from app.embeddings import embed

router = APIRouter(prefix="/api/v1/statements")
log = logging.getLogger("uvicorn.error")


class Entry(ledger.Input):
    description: str = Field(max_length=512)
    bank_reference: ledger.Label
    amount_paise: ledger.Paise
    posted_on: date


class State(TypedDict, total=False):
    owner: UUID
    entries: list[dict]
    refunds: list
    drafts: list
    candidates: list
    aliases: dict[int, str]
    semantic: bool


def normalize(value):
    return re.sub("[^a-z0-9]", "", (value or "").lower())


def merchant_text(desc):
    value = re.sub(
        r"\b(?:upi|imps|neft|rtgs|cr|refund|reversal|payment|ref|txn|return|credit|pos|purchase|via|inr|pvt|ltd|\w*\d\w*)\b",
        " ",
        desc.lower(),
    )
    return " ".join(re.findall("[a-z]+", value))[:160]


def eligible(state):
    with ledger.engine.connect() as db:
        rows = db.execute(
            text("""
            SELECT r.id,r.merchant,r.reference,r.initiated_on,r.expected_paise-r.received_paise AS balance,
                   v.refund_id IS NULL AS missing
            FROM refunds r LEFT JOIN merchant_vectors v ON (v.user_id,v.refund_id)=(r.user_id,r.id)
            WHERE r.user_id=:owner AND r.expected_paise>r.received_paise
        """),
            {"owner": state["owner"]},
        ).all()
    return {"refunds": rows}


def retrieve(state):
    entries = state["entries"]
    candidates = [{} for _ in entries]
    missing = [r for r in state["refunds"] if r.missing]
    if not state["refunds"] or not entries:
        return {"candidates": candidates, "semantic": True}
    labels = [merchant_text(e["description"]) for e in entries]
    try:
        vectors = embed([r.merchant.lower() for r in missing] + labels)
    except FileNotFoundError:
        return {"candidates": candidates, "semantic": False}
    owner = state["owner"]
    with ledger.engine.begin() as db:
        if missing:
            db.execute(
                text("""INSERT INTO merchant_vectors(user_id,refund_id,embedding)
                VALUES (:owner,:id,CAST(:v AS vector)) ON CONFLICT DO NOTHING"""),
                [
                    dict(owner=owner, id=r.id, v=Vector(v).to_text())
                    for r, v in zip(missing, vectors)
                ],
            )
        for i, (e, v) in enumerate(zip(entries, vectors[len(missing) :])):
            if len(labels[i]) < 3:
                continue
            rows = db.execute(
                text("""
                SELECT r.id,1-(m.embedding <=> CAST(:v AS vector)) AS similarity
                FROM merchant_vectors m JOIN refunds r ON (r.user_id,r.id)=(m.user_id,m.refund_id)
                WHERE m.user_id=:owner AND r.expected_paise-r.received_paise>=:amount
                ORDER BY similarity DESC,r.id LIMIT 5
            """),
                dict(owner=owner, v=Vector(v).to_text(), amount=e["amount_paise"]),
            )
            candidates[i] = dict(rows.all())
    aliases = catalogue.lookup(vectors[len(missing) :])
    return {"candidates": candidates, "semantic": True, "aliases": aliases}


ALIASES = {"amzn": "amazon", "fkrt": "flipkart", "swgy": "swiggy", "mmt": "makemytrip"}


def rank(state):
    result = []
    for i, (entry, neighbors) in enumerate(zip(state["entries"], state["candidates"])):
        desc = normalize(entry["description"])
        words = set(merchant_text(entry["description"]).split())
        matches = []
        for r in [*state["refunds"], *state.get("drafts", [])]:
            if getattr(r, "initiated_on", None) and str(entry["posted_on"]) < str(r.initiated_on):
                continue
            if r.balance < entry["amount_paise"]:
                continue
            full = r.balance == entry["amount_paise"]
            ref = normalize(r.reference)
            merchant = normalize(r.merchant)
            sim = neighbors.get(r.id, 0)
            order = normalize(entry.get("order"))
            if order and ref and ref != order:
                continue
            if len(ref) >= 4 and (
                ref == order
                or ref == normalize(entry["bank_reference"])
                or ("order" not in entry and ref in desc)
            ):
                reason, score = "Reference", 98
            elif len(merchant) >= 3 and (
                merchant == desc if "order" in entry else merchant in desc
            ):
                reason, score = "Merchant", 90
            elif any(ALIASES.get(w) == merchant for w in words):
                reason, score = "Merchant alias", 85
            elif state.get("aliases", {}).get(i) == merchant:
                reason, score = "Merchant catalogue", 82
            elif sim >= (0.65 if full else 0.78):
                reason, score = "Similar merchant text", round(sim * 80)
            elif full and "order" in entry and not desc:
                reason, score = "Amount only", 30
            else:
                continue
            matches.append(
                dict(id=str(r.id), reason=reason, score=score - (0 if full else 7))
            )
        matches.sort(key=lambda m: (-m["score"], m["id"]))
        result.append({**entry, "matches": matches[:5]})
    return {"entries": result}


graph = StateGraph(State)
graph.add_node("eligible", eligible)
graph.add_node("retrieve", retrieve)
graph.add_node("rank", rank)
graph.add_edge(START, "eligible")
graph.add_edge("eligible", "retrieve")
graph.add_edge("retrieve", "rank")
graph.add_edge("rank", END)
workflow = graph.compile()


@lru_cache(maxsize=1)
def observer():
    from langfuse import Langfuse

    return Langfuse(
        public_key=settings.langfuse_public_key.get_secret_value(),
        secret_key=settings.langfuse_secret_key.get_secret_value(),
        base_url=settings.langfuse_base_url,
        should_export_span=lambda span: span.name in ("refund-reconciliation","refund-agent"),
    )


def start_trace(name="refund-reconciliation"):
    # Do not attach a LangChain callback: it would capture raw graph inputs.
    if settings.langfuse_public_key and settings.langfuse_secret_key:
        try:
            return observer().start_observation(name=name)
        except Exception:
            log.warning("Optional reconciliation tracing unavailable")
    return None


def match(report, owner, drafts=None):
    span = start_trace()
    start = monotonic()
    metrics = {"credits": len(report["entries"])}
    try:
        with tracing_context(enabled=False):
            state = workflow.invoke(
                {"owner": owner, "drafts": drafts or [], "entries": report["entries"]}
            )
        entries = state["entries"]
        metrics.update(
            suggested=sum(bool(e["matches"]) for e in entries),
            semantic=state["semantic"],
        )
        return {**report, "entries": entries, "semantic": state["semantic"]}
    finally:
        metrics["duration_ms"] = round((monotonic() - start) * 1000)
        log.info("Reconciliation metrics %s", metrics)
        if span is not None:
            try:
                span.update(metadata=metrics)
                span.end()
            except Exception:
                log.warning("Optional reconciliation tracing unavailable")


@router.post("/match")
def match_credit(entry: Entry, owner: ledger.Owner, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return match({"entries": [entry.model_dump(mode="json")]}, owner)


def read_pdf(body, owner):
    try:
        data = json.loads(body)
        password = data.get("password", "")
        raw = base64.b64decode(data["pdf"], validate=True)
        if (
            not isinstance(password, str)
            or len(password) > 256
            or not raw.startswith(b"%PDF-")
            or len(raw) > 5000000
        ):
            raise ValueError()
    except (AttributeError, TypeError, ValueError, KeyError):
        raise HTTPException(400, "Choose a valid PDF up to 5 MB.") from None
    try:
        process = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("pdf_statement.py"))],
            input=json.dumps(password).encode() + b"\n" + raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=25,
            check=True,
            env={"LANG": "en_US.UTF-8"},
        )
        report = json.loads(process.stdout)
    except (subprocess.SubprocessError, ValueError):
        raise HTTPException(
            400, "Could not process this statement. Try fewer pages or export CSV."
        ) from None
    if "error" in report:
        raise HTTPException(400, report["error"])
    return match(report, owner)


@router.post("/pdf")
async def pdf(request: Request, owner: ledger.Owner, response: Response):
    response.headers["Cache-Control"] = "no-store"
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 6800000:
            raise HTTPException(413, "Choose a PDF up to 5 MB.")
        body.extend(chunk)
    return await run_in_threadpool(read_pdf, body, owner)


@router.get("/sample")
def sample(owner: ledger.Owner, response: Response):
    response.headers["Cache-Control"] = "no-store"
    path = Path(__file__).resolve().parents[1] / "examples" / "sample-statement.pdf"
    payload = json.dumps({"pdf": base64.b64encode(path.read_bytes()).decode()})
    return {**read_pdf(payload, owner), "sample": True}
