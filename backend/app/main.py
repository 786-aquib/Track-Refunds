from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, HTTPException
from uuid import UUID
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.auth import current_user, keys
from app.db import engine
from app.ledger import router
from app.extract import router as extraction_router

app = FastAPI(title="RefundRadar API", version="0.2.0")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8081", "http://127.0.0.1:8081"],
    allow_methods=["GET", "PUT", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT r.received_paise, r.account_id, t.id, a.id, p.user_id FROM refunds r, transactions t, accounts a, profiles p LIMIT 0"))
    except SQLAlchemyError:
        raise HTTPException(503, "Database or refund schema unavailable") from None
    return {"database": "ready", "auth_configured": bool(keys)}


@app.get("/api/v1/me")
def me(user_id: UUID = Depends(current_user)):
    return {"id": user_id}


app.include_router(router)
app.include_router(extraction_router)
