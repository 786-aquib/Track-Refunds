"""Local, read-only Gmail discovery. Never forward raw messages to AI services."""

import base64
import re
import time
from datetime import datetime
from email.utils import parseaddr
from html.parser import HTMLParser
from zoneinfo import ZoneInfo
from uuid import uuid4

from app.extract import local
from app.automation import eligible_message
from app.deadlines import estimate
from fastapi import HTTPException
from pydantic import ValidationError

API = "https://gmail.googleapis.com/gmail/v1/users/me"
QUERY = '-in:sent -in:drafts {refund refunded reversal "credited" "credit received" "money returned"}'
DAYS = 30 * 86400
MAX_READ = 100


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def content(part):
    if part.get("filename"):
        return ""
    mime = part.get("mimeType", "")
    if mime.startswith("multipart/"):
        values = [content(p) for p in part.get("parts", [])]
        if mime == "multipart/alternative":
            return next(filter(bool, values), "")
        return " ".join(values)[:20000]
    if mime not in ("text/plain", "text/html"):
        return ""
    data = part.get("body", {}).get("data", "")
    value = base64.urlsafe_b64decode(data[:200000] + "==").decode("utf-8", "replace")
    if mime == "text/html":
        parser = Text()
        parser.feed(value)
        value = " ".join(parser.parts)
    return " ".join(value.split())[:16000]


def classify(message):
    payload = message["payload"]
    headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
    domain = parseaddr(headers.get("from", ""))[1].split("@")[-1].lower()[:120]
    text = headers.get("subject", "") + " " + content(payload)
    if re.search(
        r"\b(?:otp|one.time password|verification code|refund scam)\b", text, re.I
    ):
        return None
    is_refund = re.search(r"\b(?:refund\w*|reversal)\b", text, re.I)
    is_credit = re.search(r"\b(?:credited|credit received)\b", text, re.I)
    if not is_refund and not is_credit:
        return None
    ref = re.search(
        r"\b(?:utr|rrn|arn|ref(?:erence)?|txn)(?:\s*(?:id|no\.?|number))?\s*[:#-]?\s*((?=[\w/-]*\d)[\w/-]{5,100})\b",
        text,
        re.I,
    )
    promised = re.search(
        r"\b(?:will|would|should|to|yet to)\s+(?:be\s+)?credited|not (?:yet )?credited|credit card bill",
        text,
        re.I,
    )
    credit = bool(
        is_credit
        and ref
        and not promised
        and re.search(r"\b(?:a/c|account|acct|bank|card)\b", text, re.I)
    )
    if not is_refund and not credit:
        return None
    # A message is only a candidate, never proof of settlement.
    draft = local({"text": "refund " + text})["draft"]
    if credit:
        specific = re.search(
            r"(?:INR|Rs\.?|₹)\s*([\d,]+(?:\.\d{1,2})?)\s+(?:has been |is |was )?credited\b",
            text,
            re.I,
        )
        if specific:
            draft.amount = specific[1].replace(",", "")
    if (
        not draft.amount
        or not re.fullmatch(r"\d{1,10}(?:\.\d\d?)?", draft.amount)
        or not float(draft.amount)
    ):
        return None
    if not credit and (
        not draft.merchant
        or not re.search(
            r"\b(?:processed|issued|initiated|approved|refunded|reversal|successful|credited)\b",
            text,
            re.I,
        )
    ):
        return None
    ts = int(message["internalDate"]) // 1000
    posted = datetime.fromtimestamp(ts, ZoneInfo("Asia/Kolkata")).date()
    start = draft.initiated_on or posted
    order = re.search(
        r"\border\s*(?:id|number|no\.?)?\s*[:#-]?\s*#?((?=[\w/-]*\d)[\w/-]{4,100})",
        text,
        re.I,
    )
    return dict(
        order=order[1].upper() if order else "",
        id=str(uuid4()),
        kind="credit" if credit else "refund",
        merchant=draft.merchant or "",
        amount=draft.amount,
        reference=ref[1].upper()
        if credit
        else (order[1].upper() if order else draft.reference or ""),
        date=posted.isoformat(),
        sender=domain,
        auto_safe=eligible_message(payload.get("headers", []), text, domain, draft.merchant, credit),
        due=str(draft.due or estimate(start, draft.timeline) or ""),
        timeline=draft.timeline or "",
        start=start.isoformat(),
        status=draft.status,
        timestamp=ts,
    )


def discover(client, previous, now=None):
    now = int(now or time.time())
    cutoff = now - DAYS
    seen = {k: v for k, v in previous.get("seen", {}).items() if v >= cutoff}
    items = [i for i in previous.get("items", []) if i["timestamp"] >= cutoff]
    # History is only a change signal. Never fetch bodies for unrelated mail.
    # Capture the watermark before searching so concurrent arrivals are replayed.
    cursor = previous.get("history_id")
    checked = previous.get("full_check", 0)
    if cursor and not previous.get("more") and now - checked < 86400:
        delta = client.get(API + "/history", params={
            "startHistoryId": cursor, "maxResults": 1,
            "fields": "historyId,history(id),nextPageToken",
        })
        if delta.status_code != 404:
            changes = delta.raise_for_status().json()
            if not changes.get("history") and not changes.get("nextPageToken"):
                return dict(seen=seen, items=items, more=False, read=0,
                            history_id=changes.get("historyId", cursor), full_check=checked)
    profile = client.get(API + "/profile", params={"fields": "historyId"})
    watermark = profile.raise_for_status().json().get("historyId")
    params = {
        "q": f"after:{cutoff} before:{now + 1} {QUERY}",
        "maxResults": 500,
        "fields": "messages(id),nextPageToken",
    }
    read = 0
    more = False
    for page in range(10):
        resp = client.get(API + "/messages", params=params).raise_for_status().json()
        for item in resp.get("messages", []):
            mid = item["id"]
            if mid in seen:
                continue
            if read >= MAX_READ:
                more = True
                break
            raw = client.get(
                API + "/messages/" + mid,
                params={"format": "full", "fields": "internalDate,payload"},
            )
            if raw.status_code == 404:
                continue
            message = raw.raise_for_status().json()
            ts = int(message["internalDate"]) // 1000
            if ts < cutoff or ts > now:
                continue
            read += 1
            seen[mid] = ts
            try:
                candidate = classify(message)
            except (
                ValueError,
                KeyError,
                ValidationError,
                HTTPException,
                RecursionError,
            ):
                continue
            if not candidate:
                continue
            if candidate["reference"] and any(
                all(
                    candidate[k] == old[k]
                    for k in ("kind", "reference", "merchant", "amount")
                )
                for old in items
            ):
                continue
            items.append(candidate)
        if more or not resp.get("nextPageToken"):
            break
        params["pageToken"] = resp["nextPageToken"]
    else:
        more = True
    return dict(
        seen=seen,
        items=sorted(items, key=lambda x: -x["timestamp"]),
        more=more,
        read=read,
        history_id=watermark,
        full_check=now,
    )
