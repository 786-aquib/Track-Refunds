"""Read-only Gmail OAuth and optional server-side polling."""

import asyncio
from contextlib import asynccontextmanager
import json
import logging
import secrets
from time import time
from typing import Literal
from uuid import UUID, uuid4

from authlib.integrations.httpx_client import OAuth2Client
from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse, HTMLResponse
from sqlalchemy import text

from app.db import settings, engine
from app import automation, push, mail_jobs
from app.ledger import Owner, Input
from app.mail_reader import discover, API, DAYS

router = APIRouter(prefix="/api/v1/gmail")
SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
TOKEN = "https://oauth2.googleapis.com/token"
CALLBACK = "/api/v1/gmail/callback"
COOKIE = "rr_gmail"
HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
log = logging.getLogger("uvicorn.error")


class HideOAuth(logging.Filter):
    def filter(self, record):
        if (
            isinstance(record.args, tuple)
            and len(record.args) == 5
            and "/gmail/" in str(record.args[2])
        ):
            record.args = (
                *record.args[:2],
                record.args[2].split("?")[0],
                *record.args[3:],
            )
        return True


logging.getLogger("uvicorn.access").addFilter(HideOAuth())


def configured():
    return bool(
        settings.gmail_client_id
        and settings.gmail_client_secret
        and settings.gmail_encryption_key
    )


def vault():
    if not configured():
        raise HTTPException(503, "Gmail is not configured on this server.")
    return Fernet(settings.gmail_encryption_key.get_secret_value())


def seal(value):
    return vault().encrypt(json.dumps(value).encode())


def read(value):
    return json.loads(vault().decrypt(bytes(value)))


def oauth():
    return OAuth2Client(
        settings.gmail_client_id,
        settings.gmail_client_secret.get_secret_value(),
        token_endpoint_auth_method="client_secret_post",
        redirect_uri=settings.gmail_origin + CALLBACK,
        scope=SCOPE,
        code_challenge_method="S256",
        timeout=15,
    )


class Connect(Input):
    platform: Literal["native", "web", "manual"] = "manual"
    reconnect: bool = False


@router.post("/connect")
def connect(owner: Owner, body: Connect = Connect()):
    vault()
    flow = uuid4().hex
    with engine.begin() as db:
        link = db.scalar(text("SELECT connection_id FROM gmail_links WHERE user_id=:u"),
                         dict(u=owner))
        if bool(link) != body.reconnect:
            raise HTTPException(409, "Gmail connection changed. Refresh and try again.")
        options = dict(platform=body.platform, flow=flow, link=str(link) if link else None)
        db.execute(text("DELETE FROM gmail_auth WHERE user_id=:u OR expires<now()"),
                   dict(u=owner))
        ticket = db.scalar(
            text("INSERT INTO gmail_auth(user_id,challenge) VALUES(:u,:c) RETURNING ticket"),
            dict(u=owner, c=seal(options)),
        )
    # The new app shows the full disclosure before opening Google.
    route = "notice" if body.platform == "manual" and settings.gmail_origin.startswith("https://") else "start"
    return {"url": f"{settings.gmail_origin}/api/v1/gmail/{route}?ticket={ticket}", "flow": flow}


@router.get("/notice")
def notice(ticket: UUID):
    return HTMLResponse(
        f"""<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Connect Gmail · Backsy</title>
        <main style="font:17px/1.55 system-ui;color:#161712;margin:8vh auto;max-width:430px;padding:24px">
        <h1>Connect Gmail</h1>
        <p>Backsy requests read-only access across your mailbox to find refund notices and bank credits.</p>
        <p>Backsy’s hosted server processes matching emails. It does not send them to Gemini or store email bodies.
        It stores encrypted access credentials and review details. You can disconnect in Gmail discovery.</p>
        <p>Review data covers up to 30 days. Monitoring is off until enabled. Disconnect in Backsy to remove the link and review data.</p>
        <p><a href="https://backsy-refunds.vercel.app/privacy">Privacy policy</a> · <a href="https://backsy-refunds.vercel.app/terms">Terms</a></p>
        <p>Continue only if you started this request in your own app. Never share the pairing code.</p>
        <a style="display:inline-block;padding:12px 24px;background:#b5fa66;border-radius:28px;color:inherit"
        href="/api/v1/gmail/start?ticket={ticket}">Continue to Google</a>
        <p>Close this page to cancel.</p></main>""",
        headers={**HEADERS, "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"},
    )


@router.get("/start")
def start(ticket: UUID):
    verifier = secrets.token_urlsafe(48)
    state = uuid4()
    browser = secrets.token_urlsafe(32)
    with engine.begin() as db:
        saved = db.scalar(text("""SELECT challenge FROM gmail_auth
            WHERE ticket=:t AND expires>now() AND state IS NULL FOR UPDATE"""), dict(t=ticket))
        options = read(saved) if saved else {}
        updated = db.scalar(
            text("""UPDATE gmail_auth SET state=:s,challenge=:c
        WHERE ticket=:t AND expires>now() AND state IS NULL RETURNING user_id"""),
            dict(t=ticket, s=state, c=seal([verifier, browser, options])),
        )
        if not updated:
            raise HTTPException(400, "Link expired. Connect again from Backsy.")
    with oauth() as client:
        url, _ = client.create_authorization_url(
            "https://accounts.google.com/o/oauth2/v2/auth",
            state=str(state),
            code_verifier=verifier,
            access_type="offline",
            prompt="consent select_account",
        )
    response = RedirectResponse(url, headers=HEADERS)
    response.set_cookie(
        COOKIE,
        browser,
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=settings.gmail_origin.startswith("https:"),
        path=CALLBACK,
    )
    return response


def finish(message):
    result = HTMLResponse(
        '<meta name="viewport" content="width=device-width"><title>Backsy</title><main style="font:18px system-ui;color:#164535;margin:12% auto;padding:24px;max-width:460px"><h2>Backsy</h2>'
        + message
        + "</main>",
        headers=HEADERS,
    )
    result.delete_cookie(COOKIE, path=CALLBACK)
    return result


def handoff(options, pin):
    # No Google credentials or email addresses travel through the app link.
    web = options["platform"] == "web"
    base = "https://backsy-refunds.vercel.app/gmail-return" if web else "com.aquibmahmood.backsy://gmail"
    url = f"{base}#{options['flow']}.{pin}"
    nonce = secrets.token_hex(16)
    result = finish(
        f'<p>Returning to Backsy…</p><a href="{url}">Open Backsy</a>'
        f'<p>If the app did not open, enter this code within ten minutes. Never share it.</p><h2>{pin}</h2>'
        f'<script nonce="{nonce}">location.replace({json.dumps(url)})</script>'
    )
    result.headers["Content-Security-Policy"] = (
        f"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; frame-ancestors 'none'"
    )
    return result


@router.get("/callback")
def callback(request: Request, state: str = "", code: str = ""):
    failure = "Gmail connection was cancelled or expired. Return to Backsy and try again."
    try:
        with engine.begin() as db:
            row = db.execute(
                text(
                    "SELECT user_id,challenge FROM gmail_auth WHERE state=:s AND expires>now() FOR UPDATE"
                ),
                dict(s=UUID(state)),
            ).first()
            if not row:
                return finish(failure)
            verifier, cookie, *extra = read(row.challenge)
            options = extra[0] if extra else {}
            if not secrets.compare_digest(cookie, request.cookies.get(COOKIE, "")):
                return finish(failure)
            db.execute(
                text("DELETE FROM gmail_auth WHERE user_id=:u"), dict(u=row.user_id)
            )
            if not code:
                return finish(failure)
            with oauth() as client:
                token = client.fetch_token(
                    TOKEN,
                    code=code,
                    code_verifier=verifier,
                    grant_type="authorization_code",
                )
                if SCOPE not in token.get("scope", "").split() or not token.get(
                    "refresh_token"
                ):
                    return finish(
                        "Read-only access was not granted. Retry from the app."
                    )
                address = (
                    client.get(API + "/profile", params={"fields": "emailAddress"})
                    .raise_for_status()
                    .json()["emailAddress"]
                )
            pin = f"{secrets.randbelow(100000000):08d}"
            db.execute(
                text(
                    "INSERT INTO gmail_auth(user_id,state,challenge) VALUES(:u,gen_random_uuid(),:c)"
                ),
                dict(
                    u=row.user_id,
                    c=seal(
                        dict(pin=pin, address=address, refresh=token["refresh_token"], link=options.get("link"))
                    ),
                ),
            )
        if options.get("platform") in ("web", "native"):
            return handoff(options, pin)
        return finish(
            f"Return to your own Backsy app and enter this code within 10 minutes. Never share it.<h2>{pin}</h2>"
        )
    except Exception as exc:
        log.warning("Google callback failed (%s)", type(exc).__name__)
        return finish(failure)


class Pair(Input):
    code: str


@router.post("/pair")
def pair(owner: Owner, body: Pair):
    with engine.begin() as db:
        challenge = db.scalar(
            text(
                "SELECT challenge FROM gmail_auth WHERE user_id=:u AND expires>now() FOR UPDATE"
            ),
            dict(u=owner),
        )
        data = read(challenge) if challenge else None
        if isinstance(data, dict) and "pin" in data:
            db.execute(text("DELETE FROM gmail_auth WHERE user_id=:u"), dict(u=owner))
            if secrets.compare_digest(data.pop("pin").encode(), body.code.encode()):
                previous = data.pop("link", None)
                if previous:
                    link = db.execute(text("""SELECT secret FROM gmail_links
                        WHERE user_id=:u AND connection_id=:id FOR UPDATE"""),
                        dict(u=owner, id=UUID(previous))).first()
                    if not link or read(link.secret)["address"].casefold() != data["address"].casefold():
                        raise HTTPException(409, "Select the originally connected Gmail address.")
                    db.execute(text("""UPDATE gmail_links SET secret=:secret, problem=NULL,
                        next_scan=now()+interval '15 minutes' WHERE user_id=:u"""),
                        dict(u=owner, secret=seal(data)))
                else:
                    db.execute(
                        text("INSERT INTO gmail_links(user_id,secret) VALUES (:u,:secret)"),
                        dict(u=owner, secret=seal(data)),
                    )
                return {"ok": True}
    raise HTTPException(400, "Incorrect or expired code. Restart Google sign-in.")


def recent(report, now=None):
    cutoff = (time() if now is None else now) - DAYS
    return {
        **report,
        **({"merchant_retry": {k: ts for k, ts in report["merchant_retry"].items() if ts >= cutoff}}
           if "merchant_retry" in report else {}),
        "seen": {key: ts for key, ts in report.get("seen", {}).items() if ts >= cutoff},
        "items": [item for item in report.get("items", []) if item["timestamp"] >= cutoff],
    }


def expire_reviews():
    # Process encrypted reports in batches, even for paused connections.
    cursor = UUID(int=0)
    while True:
        with engine.begin() as db:
            rows = db.execute(text("""SELECT user_id,report FROM gmail_links
                WHERE report IS NOT NULL AND user_id>:cursor ORDER BY user_id
                LIMIT 25 FOR UPDATE SKIP LOCKED"""), {"cursor": cursor}).all()
            for row in rows:
                cursor = row.user_id
                try:
                    original = read(row.report)
                    clean = recent(original)
                except Exception:
                    log.warning("Unable to check an encrypted Gmail report")
                    continue
                if clean != original:
                    db.execute(text("UPDATE gmail_links SET report=:r WHERE user_id=:u"),
                               dict(r=seal(clean) if clean["seen"] or clean["items"] else None, u=cursor))
        if len(rows) < 25:
            return


@router.post("/clear")
def clear_review(owner: Owner):
    with engine.begin() as db:
        db.execute(text("""UPDATE gmail_links SET monitoring=false,automate_after=NULL,report=NULL,
                   problem=NULL,synced_at=NULL,sync_lease=NULL,lease_until=NULL,failures=0
                   WHERE user_id=:u"""), dict(u=owner))
        mail_jobs.clear(db,owner)
        db.execute(text("""DELETE FROM push_jobs USING push_devices d
            WHERE push_jobs.digest=d.digest AND d.user_id=:u"""), dict(u=owner))
    return {"ok": True}


@router.get("/status")
def status(owner: Owner, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with engine.connect() as db:
        link = db.execute(
            text("""SELECT g.*, (SELECT count(*) FROM refund_activity
                WHERE user_id=:u AND read_at IS NULL) AS unread_updates
                FROM gmail_links g WHERE user_id=:u"""), dict(u=owner)
        ).first()
    if not link:
        return {"configured": configured(), "connected": False}
    report = recent(read(link.report)) if link.report else {}
    return dict(
        configured=True,
        connected=True,
        address=read(link.secret)["address"],
        monitoring=link.monitoring,
        automation=link.automate_after is not None,
        unread_updates=link.unread_updates,
        synced_at=link.synced_at,
        problem=link.problem,
        reconnect=bool(link.problem and link.problem.startswith("Google access expired")),
        more=report.get("more", False),
        count=len(report.get("seen", {})),
        # In automatic mode only actual ledger updates are user-facing.
        items=[] if link.automate_after else [
            i for i in report.get("items", []) if i.get("supported") and i.get("amount") and i.get("merchant")
        ],
        incomplete=[],
    )


WORKERS = 6


def claim(db, limit=WORKERS):
    return db.execute(text("""UPDATE gmail_links SET sync_lease=gen_random_uuid(),
        lease_until=now()+interval '4 minutes' WHERE user_id IN (
        SELECT user_id FROM gmail_links WHERE monitoring AND next_scan<=now()
        AND (lease_until IS NULL OR lease_until<=now())
        AND (problem IS NULL OR problem NOT LIKE 'Google access expired%')
        ORDER BY next_scan LIMIT :n FOR UPDATE SKIP LOCKED)
        RETURNING user_id,sync_lease"""), dict(n=limit)).all()


def scan(owner, automatic=False, lease=None):
    with engine.begin() as db:
        if not lease:
            lease = db.scalar(text("""UPDATE gmail_links SET sync_lease=gen_random_uuid(),
                lease_until=now()+interval '4 minutes' WHERE user_id=:u
                AND (lease_until IS NULL OR lease_until<=now()) RETURNING sync_lease"""),dict(u=owner))
        args = dict(u=owner, lease=lease)
        link = db.execute(text("""SELECT * FROM gmail_links
            WHERE user_id=:u AND sync_lease=:lease"""),args).first()
        if not link:
            if automatic:
                return
            raise HTTPException(409, "Gmail is disconnected or a scan is already running.")
        if automatic and not link.monitoring:
            db.execute(text("UPDATE gmail_links SET lease_until=NULL,sync_lease=NULL WHERE user_id=:u AND sync_lease=:lease"),args)
            return
    problem = None
    try:
        secret = read(link.secret)
        previous = read(link.report) if link.report else {}
        known = {item["id"] for item in previous.get("items", [])}
        with oauth() as client:
            token = client.refresh_token(TOKEN, refresh_token=secret["refresh"])
            report = discover(client, previous)
            secret["refresh"] = token.get("refresh_token") or secret["refresh"]
    except Exception as exc:
        problem = "Gmail sync failed. Retry or reconnect if access expired."
        if getattr(exc, "error", None) == "invalid_grant":
            problem = "Google access expired. Reconnect Gmail to resume scans."
        log.warning("Gmail sync failed (%s)", type(exc).__name__)
    with engine.begin() as db:
        current = db.execute(text("""SELECT * FROM gmail_links WHERE user_id=:u
            AND sync_lease=:lease FOR UPDATE"""),args).first()
        if not current or current != link:
            db.execute(text("UPDATE gmail_links SET lease_until=NULL,sync_lease=NULL WHERE user_id=:u AND sync_lease=:lease"),args)
            if automatic:
                return
            raise HTTPException(409, "Gmail settings changed. Scan again.")
        failures = min(link.failures + 1, 8) if problem else 0
        delay = min(3600, 60 * 2 ** failures) if problem else 900
        if not problem:
            if mail_jobs.enabled():
                events=report.pop("_events",[])
                if link.automate_after:
                    mail_jobs.enqueue(db,link,events,seal,not report.get("more"))
                delay=15 if report.get('more') else (120 if report.get('read') or not automatic else 900)
            if not link.automate_after and any(i["id"] not in known for i in report["items"]):
                push.enqueue(db, owner)
            db.execute(
                text(
                    """UPDATE gmail_links SET synced_at=now(),report=:r,secret=:s WHERE user_id=:u"""
                ),
                dict(u=owner, r=seal(report), s=seal(secret)),
            )
            if not mail_jobs.enabled() and link.automate_after and not report.get("more"):
                try:
                    with db.begin_nested():
                        if automation.apply(db, owner, report["items"], link.automate_after):
                            push.enqueue(db, owner)
                except Exception as exc:
                    log.warning("Automatic updates deferred (%s)", type(exc).__name__)
                    problem = "Automatic updates paused for this scan. Backsy will retry on the next scan."
        db.execute(text("""UPDATE gmail_links SET problem=:p, failures=:f,
            next_scan=clock_timestamp()+interval '1 second' * :delay,
            sync_lease=NULL,lease_until=NULL WHERE user_id=:u"""),
            dict(u=owner,p=problem,f=failures,delay=delay))
    if problem and not automatic:
        raise HTTPException(502, problem)
    return {"ok": not problem}


@router.post("/scan")
def manual(owner: Owner):
    return scan(owner)


class Monitoring(Input):
    enabled: bool


@router.post("/monitor")
def monitor(body: Monitoring, owner: Owner):
    with engine.begin() as db:
        result = db.execute(
            text(
                "UPDATE gmail_links SET monitoring=:m,next_scan=now() WHERE user_id=:u"
            ),
            dict(m=body.enabled, u=owner),
        )
        if not result.rowcount:
            raise HTTPException(409, "Connect Gmail first.")
    return {"ok": True}


@router.post("/dismiss")
def dismiss(body: dict, owner: Owner):
    with engine.begin() as db:
        data = db.scalar(
            text("SELECT report FROM gmail_links WHERE user_id=:u FOR UPDATE"),
            dict(u=owner),
        )
        if data:
            report = read(data)
            report["items"] = [i for i in report["items"] if i["id"] != body.get("id")]
            db.execute(
                text("UPDATE gmail_links SET report=:r WHERE user_id=:u"),
                dict(r=seal(report), u=owner),
            )
    return {"ok": True}


@router.post("/disconnect")
def disconnect(owner: Owner):
    with engine.begin() as db:
        db.execute(text("DELETE FROM gmail_auth WHERE user_id=:u"), dict(u=owner))
        db.execute(text("DELETE FROM gmail_links WHERE user_id=:u"), dict(u=owner))
    return {"ok": True}


def take_one():
    with engine.begin() as db:
        rows = claim(db, 1)
    if rows:
        owner, lease = rows[0]
        scan(owner, True, lease)
    return bool(rows)


async def loop():
    while True:
        try:
            if await asyncio.to_thread(take_one):
                continue
        except Exception as exc:
            log.warning("Gmail polling temporarily unavailable (%s)", type(exc).__name__)
        await asyncio.sleep(15)


def maintain():
    with engine.begin() as db:
        db.execute(text("DELETE FROM gmail_auth WHERE expires<=now()"))
        db.execute(text("DELETE FROM mail_events WHERE received_at<now()-interval '30 days'"))
    expire_reviews()


async def maintenance():
    while True:
        try:
            await asyncio.to_thread(maintain)
        except Exception:
            log.warning("Review expiration temporarily unavailable")
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(app):
    workers = [asyncio.create_task(push.loop())]
    if configured():
        workers.append(asyncio.create_task(maintenance()))
        if mail_jobs.enabled():
            workers.append(asyncio.create_task(mail_jobs.loop(engine,read)))
        workers.extend(asyncio.create_task(loop()) for _ in range(WORKERS))
    try:
        yield
    finally:
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
