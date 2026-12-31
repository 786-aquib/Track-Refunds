"""Signed webhook for a single allowlisted WhatsApp pilot sender."""
import hmac
import json
import re
import time
from collections import OrderedDict

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse

from app.db import settings
from app import wa_chat, operations
from starlette.concurrency import run_in_threadpool

router = APIRouter(include_in_schema=False)
PATH = "/api/v1/whatsapp/webhook"
# Single-process test only. Use durable deduplication before a public rollout.
_seen = OrderedDict()


def count(stage):
    with operations.lock:
        operations.counts["whatsapp." + stage] += 1


def error_code(response):
    try:
        code = response.json()["error"]["code"]
        return code if type(code) is int and 0 < code < 1000000 else 0
    except (KeyError, TypeError, ValueError):
        return 0


@router.get("/ops/whatsapp")
async def diagnostics(request: Request):
    operations.require_operator(request)
    account = request.query_params.get("account", "")
    app_id = request.query_params.get("app_id", "")
    if not all(re.fullmatch("[0-9]{5,24}", x) for x in (account, app_id)):
        raise HTTPException(400)
    phone, version = settings.whatsapp_phone_id, settings.whatsapp_graph_version
    if not (wa_chat.enabled() and re.fullmatch("[0-9]+", phone)
            and re.fullmatch(r"v[0-9]+\.[0-9]+", version)):
        return {"enabled": False}
    headers = {"Authorization": "Bearer " + settings.whatsapp_access_token.get_secret_value()}
    result = {"enabled": True}
    async with httpx.AsyncClient(timeout=6, follow_redirects=False) as client:
        for name, path in (("phone", phone + "?fields=id"), ("subscriptions", account + "/subscribed_apps")):
            try:
                res = await client.get(f"https://graph.facebook.com/{version}/{path}", headers=headers)
                result[name] = res.status_code
                if not res.is_success:
                    result[name + "_error"] = error_code(res)
                elif name == "subscriptions":
                    data = res.json()
                    result["subscribed"] = any(
                        item.get("whatsapp_business_api_data", {}).get("id") == app_id
                        for item in data["data"])
                    result["more"] = bool(data.get("paging", {}).get("next"))
            except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
                result[name] = "unavailable"
    return result


@router.get(PATH, response_class=PlainTextResponse)
def verify(request: Request):
    token = settings.whatsapp_verify_token
    if not token:
        raise HTTPException(404)
    q = request.query_params
    challenge = q.get("hub.challenge", "")
    if (q.get("hub.mode") != "subscribe" or not re.fullmatch("[0-9]{1,64}", challenge)
            or not hmac.compare_digest(q.get("hub.verify_token", "").encode(),
                                       token.get_secret_value().encode())):
        raise HTTPException(403)
    return challenge


def messages(payload, phone, sender):
    if payload.get("object") != "whatsapp_business_account":
        return
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            if (change.get("field") != "messages" or value.get("messaging_product") != "whatsapp"
                    or value.get("metadata", {}).get("phone_number_id") != phone):
                count("other_destination")
                continue
            for status in value.get("statuses", []):
                state = status.get("status")
                if state in ("sent", "delivered", "read", "failed"):
                    count(state)
            for msg in value.get("messages", []):
                if msg.get("from") != sender:
                    count("other_sender")
                    continue
                if (msg.get("type") in ("text", "image")
                        and (msg.get("type") == "image" or isinstance(msg.get("text", {}).get("body"), str))
                        and isinstance(msg.get("id"), str) and msg["id"]
                        and 0 <= time.time() - int(msg.get("timestamp", 0)) <= 300):
                    count("accepted")
                    yield msg
                else:
                    count("unsupported_or_stale")


async def read_image(version, phone, token, media_id):
    import base64
    from urllib.parse import urlsplit
    from app.extract import prepare, recognize, Source
    from pydantic import ValidationError
    if not re.fullmatch(r"[0-9]{1,40}", media_id):
        return ""
    try:
        headers = {"Authorization": "Bearer " + token}
        async with httpx.AsyncClient(timeout=8, follow_redirects=False) as client:
            response = await client.get(f"https://graph.facebook.com/{version}/{media_id}",
                                        params={"phone_number_id": phone}, headers=headers)
            response.raise_for_status()
            url = response.json()["url"]
            parsed = urlsplit(url)
            if parsed.scheme != "https" or parsed.netloc != "lookaside.fbsbx.com":
                return ""
            raw = bytearray()
            async with client.stream("GET", url, headers=headers) as stream:
                stream.raise_for_status()
                async for data in stream.aiter_bytes():
                    if len(raw) + len(data) > 4_000_000:
                        return ""
                    raw.extend(data)
        def ocr():
            source = Source(image=base64.b64encode(raw).decode())
            return recognize(prepare({"source":source})["image"])
        return await run_in_threadpool(ocr)
    except (HTTPException, httpx.HTTPError, KeyError, TypeError, ValueError, ValidationError):
        return ""


async def reply(version, phone, sender, token, body="Backsy test connection is working. No account data was accessed."):
    async with httpx.AsyncClient(timeout=5) as client:
        response = await client.post(
            f"https://graph.facebook.com/{version}/{phone}/messages",
            headers={"Authorization": "Bearer " + token},
            json={"messaging_product": "whatsapp", "to": sender, "type": "text",
                  "text": {"body": body}},
        )
        count("submitted" if response.is_success else f"rejected_{error_code(response)}")
        return response.is_success


@router.post(PATH)
async def receive(request: Request):
    count("received")
    secret, token = settings.whatsapp_app_secret, settings.whatsapp_access_token
    phone, version = settings.whatsapp_phone_id, settings.whatsapp_graph_version
    sender = settings.whatsapp_test_sender
    if not (secret and token and sender and re.fullmatch(r"[0-9]+", phone or "")
            and re.fullmatch(r"v[0-9]+\.[0-9]+", version or "")):
        raise HTTPException(404)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 262144:
            raise HTTPException(413)
        raw.extend(chunk)
    expected = "sha256=" + hmac.digest(secret.get_secret_value().encode(), raw, "sha256").hex()
    if not hmac.compare_digest(expected.encode(), request.headers.get("x-hub-signature-256", "").encode()):
        count("invalid_signature")
        raise HTTPException(403)
    count("signed")
    destination = sender.get_secret_value()
    try:
        events = list(messages(json.loads(raw), phone, destination))
    except (ValueError, AttributeError, TypeError, RecursionError, OverflowError):
        raise HTTPException(400) from None
    for msg in events:
        mid = msg["id"]
        image = msg["type"] == "image"
        body = "" if image else msg["text"]["body"]
        if image or body.strip().lower() != "ping":
            if not wa_chat.enabled():
                count("disabled")
                continue
            if image and await run_in_threadpool(wa_chat.connected, destination):
                body = await read_image(version, phone, token.get_secret_value(),
                                        str((msg.get("image") or {}).get("id","")))
            answer = await run_in_threadpool(wa_chat.dispatch, destination, mid, body,
                                             int(msg["timestamp"]), image)
            if answer:
                try:
                    ok = await reply(version, phone, destination, token.get_secret_value(), answer)
                except httpx.HTTPError:
                    ok = False
                if not ok:
                    # Permit redelivery without retaining financial message content.
                    await run_in_threadpool(wa_chat.retry, mid)
                    raise HTTPException(503)
            continue
        if mid in _seen:
            continue
        _seen[mid] = True
        if len(_seen) > 512:
            _seen.popitem(last=False)
        try:
            ok = await reply(version, phone, destination, token.get_secret_value())
        except httpx.HTTPError:
            ok = False
        if not ok:
            _seen.pop(mid, None)
            raise HTTPException(503)
    return {"ok": True}
