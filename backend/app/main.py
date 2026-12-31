from app import wa_chat
from app import whatsapp
from app.agent import router as agent_router
from app.insights import router as insights_router
from app.recovery import router as recovery_router
from fastapi.responses import HTMLResponse
from fastapi.exceptions import RequestValidationError
from app import operations, push, gmail, lifecycle, automation
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, HTTPException
from uuid import UUID
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.auth import current_user, keys
from app.db import engine, settings
from app.ledger import router
from app.reconcile import router as reconciliation_router
from app.extract import router as extraction_router

app = FastAPI(title="Backsy API", version="0.6.0", lifespan=gmail.lifespan)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://backsy-refunds.vercel.app",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
    ],
    allow_methods=["GET", "PUT", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


# Search Console checks this exact URL periodically to retain ownership.
@app.get("/googlec9505836d7ecf1ae.html", response_class=HTMLResponse, include_in_schema=False)
def google_site_verification():
    return "google-site-verification: googlec9505836d7ecf1ae.html"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/capabilities")
def capabilities():
    import os
    from app import mail_jobs
    from app.extract import screenshot_available
    return {
        "gmail_parser": ("v16" if os.getenv("GMAIL_V16") == "1" else "v14") if mail_jobs.enabled() else "legacy",
        "gemini_configured": bool(settings.google_api_key),
        "gmail_configured": gmail.configured(),
        "screenshot_reader": screenshot_available(),
    }


@app.get("/ready")
def ready():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT sync_lease, lease_until, failures FROM gmail_links, push_jobs, push_devices LIMIT 0"))
            connection.execute(text("SELECT embedding FROM merchant_vectors LIMIT 0"))
            connection.execute(text("SELECT r.received_paise, r.account_id, t.id, a.id, p.user_id FROM refunds r, transactions t, accounts a, profiles p LIMIT 0"))
    except SQLAlchemyError:
        raise HTTPException(503, "Database or refund schema unavailable") from None
    return {"database": "ready", "auth_configured": bool(keys)}


@app.get("/api/v1/me")
def me(user_id: UUID = Depends(current_user)):
    return {"id": user_id}


app.middleware("http")(operations.measure)
app.add_exception_handler(RequestValidationError, operations.invalid)
app.get("/ops/metrics", include_in_schema=False)(operations.metrics)
app.include_router(whatsapp.router)
app.include_router(wa_chat.router)
app.include_router(push.router)
app.include_router(router)
app.include_router(extraction_router)
app.include_router(reconciliation_router)
app.include_router(gmail.router)
app.include_router(automation.router)
app.include_router(lifecycle.router)
app.include_router(recovery_router)
app.include_router(insights_router)
app.include_router(agent_router)
