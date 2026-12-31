"""Per-process safeguards. No request content or identities in telemetry."""
import os
from collections import Counter, OrderedDict
from secrets import compare_digest
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.db import settings, engine

lock = Lock()
counts = Counter({"merchant_lite.enabled": int(os.getenv("GMAIL_LITE_SHADOW","1") == "1")})
windows = OrderedDict()


def limit(owner, path):
    if not path.startswith(("/api/v1/whatsapp/", "/api/v1/insights", "/api/v1/extract", "/api/v1/recovery",
                            "/api/v1/statements", "/api/v1/gmail/scan",
                            "/api/v1/gmail/connect", "/api/v1/push")):
        return
    minute = int(monotonic()) // 60
    with lock:
        start, used = windows.get(owner, (minute, 0))
        used = used if start == minute else 0
        if used >= 20:
            raise HTTPException(429, "Please wait a minute before retrying.", headers={"Retry-After": "60"})
        windows[owner] = (minute, used + 1)
        windows.move_to_end(owner)
        if len(windows) > 10000:
            windows.popitem(last=False)


async def measure(request, call_next):
    started = monotonic()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response
    finally:
        elapsed = monotonic() - started
        with lock:
            counts["requests"] += 1
            counts[f"http_{status // 100}xx"] += 1
            counts["elapsed_ms"] += round(elapsed * 1000)
            counts["over_2s"] += int(elapsed > 2)


async def invalid(request, exc):
    return JSONResponse({"detail": "Check the submitted fields and try again."}, status_code=422)


def require_operator(request: Request):
    key = settings.ops_metrics_token
    if not key or not compare_digest(request.headers.get("authorization", "").encode(),
                                    ("Bearer " + key.get_secret_value()).encode()):
        raise HTTPException(404)


def metrics(request: Request):
    require_operator(request)
    with engine.connect() as db:
        queue = db.execute(text("""SELECT
            count(*) FILTER (WHERE monitoring AND next_scan<=now()) AS scans_due,
            count(*) FILTER (WHERE monitoring AND problem IS NOT NULL) AS scan_errors,
            count(*) FILTER (WHERE lease_until<now()) AS expired_leases,
            (SELECT count(*) FROM push_jobs) AS push_pending,
            (SELECT count(*) FROM push_jobs WHERE attempts>1) AS push_retries,
            (SELECT count(*) FROM push_jobs WHERE due<now()-interval '5 minutes') AS push_overdue
            FROM gmail_links""")).mappings().one()
        from app.mail_jobs import enabled
        queue = dict(queue)
        if enabled():
            queue.update(db.execute(text("""SELECT count(*) FILTER (WHERE attempts<6) AS mail_pending,
                count(*) FILTER (WHERE attempts=6) AS mail_failed,
                count(*) FILTER (WHERE attempts BETWEEN 1 AND 5) AS mail_retries FROM mail_jobs""")).mappings().one())
    with lock:
        return {"process": dict(counts), "queue": queue}
