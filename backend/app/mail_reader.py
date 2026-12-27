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
QUERY = (
    '-in:sent -in:drafts {refund refunds refunded refunding reversal reversed credited '
    '"credit received" "money returned" "money back" "money is on its way" '
    '"amount returning" "amount returned" "original payment method" '
    '"will be returned" "payment returned" "funds returned" "was returned" "has been returned" "payment returning" "funds returning" "money returning" "sent back" "on its way back"}'
)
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


def suggested_merchant(subject, body):
    # Flattened HTML often places the merchant and order in adjacent table cells.
    label = re.search(
        r"\bmerchant\s+([A-Za-z][\w&.-]*(?: [\w&.-]+){0,3}?)\s+"
        r"(?=order\b|refund (?:id|amount)\b|amount\b|payment method\b)", body, re.I,
    )
    title = re.match(
        r"^\s*([A-Za-z][\w&.-]*(?: [\w&.-]+){0,3}?)\s+refund\s+"
        r"(?:of\s+(?:INR|Rs\.?|₹)\s*\d|initiated\b|processed\b)", subject, re.I,
    )
    names = [m[1] for m in (label, title) if m]
    if not names or len({n.casefold() for n in names}) != 1:
        return None
    if re.search(r"\b(?:your|the|a|our|my|order|merchant|payment|name|id|status)\b", names[0], re.I):
        return None
    return names[0]


RETURN = re.compile(
    r"(?<!\w)(?:(?:money|payment|amount|funds)\s+(?:(?:is|was|has been|will be)\s+)?"
    r"(?:returned|returning|reversed|sent back|on its way back)|"
    r"(?:on its way back|sent back|returned) to (?:your |the )?(?:original |bank )?"
    r"(?:account|card|payment method)|(?:money|amount) back (?:to|in) (?:your|the) (?:account|bank|card)|(?:INR|Rs\.?|₹)\s*[\d,.]+ (?:will be returned|is on its way back))\b",
    re.I,
)
LABELED_AMOUNT = re.compile(
    r"\b(?:net refund|refund(?: amount| of|ed)?|amount returning to (?:you|your account)|"
    r"money returned|amount returned|amount refunded|reversal amount)"
    r"\s*[:=-]?\s*(?:INR|Rs\.?|₹)\s*(\d[\d,]*(?:\.\d{1,2})?)(?!\d|[.,]\d)", re.I,
)


def classify(message, *, missed_only=False):
    payload = message["payload"]
    headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
    domain = parseaddr(headers.get("from", ""))[1].split("@")[-1].lower()[:120]
    subject, body = headers.get("subject", ""), content(payload)
    text = subject + " " + body
    if re.search(
        r"\b(?:otp|one.time password|verification code|refund scam)\b", text, re.I
    ):
        return None
    is_refund = re.search(r"\b(?:refund\w*|reversal)\b", text, re.I)
    is_credit = re.search(r"\b(?:credited|credit received)\b", text, re.I)
    indirect = bool(RETURN.search(text))
    if not is_refund and not is_credit and not indirect:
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
    if not is_refund and not credit and not indirect:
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
    valid = bool(draft.amount and re.fullmatch(r"\d{1,10}(?:\.\d\d?)?", draft.amount)
                 and float(draft.amount))
    action = re.search(
        r"\b(?:processed|issued|initiated|approved|refunded|reversal|successful|credited)\b",
        text, re.I,
    )
    legacy = valid and (credit or bool(is_refund and draft.merchant and action))
    if missed_only and legacy:
        return None  # Never resurrect previously dismissible suggestions.
    if re.search(
        r"\b(?:refund|return)(?: request)? (?:was |has been |is )?(?:rejected|denied|declined|failed|cancelled)"
        r"\b|\b(?:not eligible for (?:a )?refund|no refund (?:is|will|was)|not refundable)\b", text, re.I,
    ):
        return None
    if credit and not valid:
        return None
    if not credit:
        if not (indirect or action or re.search(r"\brefund (?:is pending|will be issued|is on its way)\b", text, re.I)):
            return None
        if not draft.merchant:
            draft.merchant = suggested_merchant(subject, body)
        gateway = re.search(
            r"\bon behalf of\s+([A-Za-z][\w&-]*(?: [\w&-]+){0,3}?)(?=\s+(?:for|order|refund)|[.,;]|$)",
            text, re.I,
        )
        if gateway:
            draft.merchant = gateway[1]
            legacy = False
        other_price = re.search(
            r"\b(?:purchase|original|order|fee|charge|balance|discount|charges)"
            r"(?: amount| total| price| of)?\s*[:=-]?\s*(?:INR|Rs\.?|₹)\s*\d", text, re.I,
        )
        if other_price:
            legacy = False
        if not valid or other_price:
            values = {v.replace(",", "") for v in LABELED_AMOUNT.findall(text)}
            value = next(iter(values)) if len(values) == 1 else ""
            draft.amount = value if re.fullmatch(r"\d{1,10}(?:\.\d{1,2})?", value) and float(value) else None
        if not draft.amount and not (draft.merchant or re.search(r"\border\s*(?:id)?\s*[:#-]?\s*\w*\d", text, re.I)):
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
        amount=draft.amount or "",
        reference=ref[1].upper()
        if credit
        else (order[1].upper() if order else draft.reference or ""),
        date=posted.isoformat(),
        sender=domain,
        auto_safe=legacy and eligible_message(payload.get("headers", []), text, domain, draft.merchant, credit),
        due=str(draft.due or estimate(start, draft.timeline) or ""),
        timeline=draft.timeline or "",
        start=start.isoformat(),
        status=draft.status if legacy else "Check details",
        timestamp=ts,
    )


def discover(client, previous, now=None):
    now = int(now or time.time())
    cutoff = now - DAYS
    seen = {k: v for k, v in previous.get("seen", {}).items() if v >= cutoff}
    # Recheck legacy skips once, within the normal scan budget and retention window.
    retry = {k: v for k, v in previous.get("merchant_retry", {}).items() if v >= cutoff}
    if not previous.get("merchant_v2"):
        retry, seen = seen, {}
    items = [i for i in previous.get("items", []) if i["timestamp"] >= cutoff]
    # History is only a change signal. Never fetch bodies for unrelated mail.
    # Capture the watermark before searching so concurrent arrivals are replayed.
    cursor = previous.get("history_id")
    checked = previous.get("full_check", 0)
    if cursor and not retry and not previous.get("more") and now - checked < 86400:
        delta = client.get(API + "/history", params={
            "startHistoryId": cursor, "maxResults": 1,
            "fields": "historyId,history(id),nextPageToken",
        })
        if delta.status_code != 404:
            changes = delta.raise_for_status().json()
            if not changes.get("history") and not changes.get("nextPageToken"):
                return dict(seen=seen, items=items, more=False, read=0,
                            merchant_v2=True, history_id=changes.get("historyId", cursor), full_check=checked)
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
                candidate = classify(message, missed_only=retry.pop(mid, None) is not None)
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
        merchant_v2=True, merchant_retry=retry if more else {},
        history_id=watermark,
        full_check=now,
    )
