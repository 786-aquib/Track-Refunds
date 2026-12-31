"""Local, read-only Gmail discovery. Never forward raw messages to AI services."""

import base64
import logging
import re
import time
from datetime import datetime, timezone
from email.utils import parseaddr
from html.parser import HTMLParser
from zoneinfo import ZoneInfo
from uuid import uuid4

from app.extract import local
from app import mail_jobs, refund_evidence
from app.automation import STORES, eligible_message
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


# Gmail evidence must describe a specific refund, not a policy, promotion or order total.
MONEY = r"(?:₹|\bINR|\bRs\.?)\s*(\d[\d,]*(?:\.\d{1,2})?)(?!\d|[.,]\d)"
ORDER = re.compile(r"\border\s*(?:id|number|no\.?)?\s*[:#-]?\s*#?((?=[\w/-]*\d)[\w/-]{4,100})", re.I)
CONFIRMED = re.compile(
    r"\brefund(?: of " + MONEY + r")?(?: for (?:your )?order\s*#?[\w/-]+)?\s+"
    r"(?:(?:has been|is|was|successfully)\s+)?(?:successfully\s+)?(?:initiated|issued|processed|approved)\b"
    r"|\b(?:initiated|issued|processed|approved)\s+(?:(?:a|your|the)\s+)?(?:partial\s+)?refund\b"
    r"|\b(?:we(?:'ve| have)?|has been|was)\s+refunded\b", re.I,
)
UNCERTAIN = re.compile(
    r"\b(?:if|once|when)\s+(?:your |the |a )?(?:return|refund)\b"
    r"|\b(?:not|never|no|without)\s+(?:yet\s+)?(?:a\s+)?(?:refund|initiated|processed|credited|issued)\b"
    r"|\b(?:refund (?:policy|eligibility|request|scam)|eligible for (?:a )?refund|"
    r"cashback|gift card offer|failed|declined|denied|rejected|unsuccessful|debited|"
    r"forwarded message|original message)\b|^\s*(?:re|fwd?):", re.I,
)


def evidence(text, amount, merchant, credit, reference):
    if not amount or not merchant or UNCERTAIN.search(text) or refund_evidence.FUTURE.search(text):
        return False
    if len({v.upper() for v in ORDER.findall(text)}) > 1:
        return False
    if credit:
        paid = re.findall(MONEY + r"\s+(?:(?:has been|was|is)\s+)?credited\b", text, re.I)
        return bool(reference and re.search(r"\brefund(?:ed)?\b", text, re.I)
                    and len(paid) == 1 and paid[0].replace(",", "") == amount)
    if not CONFIRMED.search(text):
        return False
    # A purchase price or unrelated amount next to a generic status is insufficient.
    labeled = {v.replace(",", "") for v in LABELED_AMOUNT.findall(text)}
    if not labeled:
        labeled = {v.replace(",", "") for v in re.findall(
            r"\b(?:refund (?:initiated|issued|processed|approved)|refunded|refund amount)"
            r"\s*(?:for|of|is|:|-)?\s*" + MONEY, text, re.I)}
    return labeled == {amount}


def receipt_time(item):
    return datetime.fromtimestamp(item["received_at_ms"] / 1000, timezone.utc)


def returned_notice(message, domain, text):
    """A structured merchant claim can start tracking, never prove settlement."""
    from decimal import Decimal
    normalized = re.sub(r"[–—]", "-", text)
    if (UNCERTAIN.search(text) or refund_evidence.FUTURE.search(text)
            or re.search(r"(?i)\b(?:otp|verification code|not sent|never sent|will send|if we|unless|retracted|cancelled refund|refund cancelled)\b", text)):
        return None
    sent = re.findall(r"\b(?:we(?:['’]ve| have)?|and)\s+sent\s+" + MONEY +
                      r"\s+back to (?:your |the )?(?:original )?(?:payment method|card|account)\b", text, re.I)
    labels = LABELED_AMOUNT.findall(normalized)
    names = re.findall(r"\bmerchant\s*[:-]\s*([a-z][\w&.'-]*(?: [\w&.'-]+){0,4}?)\s+(?:[-•*]\s*)?order\b", normalized, re.I)
    orders = {o.upper() for o in ORDER.findall(normalized)}
    if len(sent) != 1 or len(labels) != 1 or len(names) != 1 or len(orders) != 1:
        return None
    if not all(re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?", v) for v in sent + labels):
        return None
    value = Decimal(sent[0].replace(",", ""))
    if not 0 < value < 10**10 or value != Decimal(labels[0].replace(",", "")):
        return None
    ms = int(message["internalDate"])
    day = datetime.fromtimestamp(ms / 1000, ZoneInfo("Asia/Kolkata")).date()
    window = re.search(r"\bbank may take (\d{1,2}(?:\s*-\s*\d{1,2})? (?:business |working )?days?)\b", normalized, re.I)
    timeline = window[1] if window else ""
    order = orders.pop()
    return dict(id=str(uuid4()), kind="refund", order=order, reference=order,
                merchant=names[0], amount=f"{value:.2f}", sender=domain,
                timestamp=ms // 1000, received_at_ms=ms, date=str(day), start=str(day),
                timeline=timeline, due=str(estimate(day, timeline) or ""), due_estimated=bool(timeline),
                explicit_start=False, status="Check details", supported=True,
                auto_safe=False, review_notice=True)


def classify(message, *, missed_only=False):
    payload = message["payload"]
    headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
    domain = parseaddr(headers.get("from", ""))[1].split("@")[-1].lower()[:120]
    subject, body = headers.get("subject", ""), content(payload)
    text = subject + " " + body
    result = _classify(message, missed_only, payload, domain, subject, body, text)
    if not (result and result.get("supported")) and "back to" in text.lower():
        result = returned_notice(message, domain, text) or result
    import os
    if os.getenv("GMAIL_LITE_SHADOW", "1") == "1":
        try:
            from app.merchant_lite import observe as observe_lite
            observe_lite(payload.get("headers", []), domain, text, result)
        except Exception:
            from app.operations import counts, lock
            with lock:
                counts["merchant_lite.unavailable"] += 1
    if not mail_jobs.enabled() and os.getenv("GMAIL_V9_SHADOW") == "1":
        try:
            from app.merchant_shadow import observe as observe_v9
            observe_v9(payload.get("headers", []), domain, text, result)
        except Exception:
            from app.operations import counts, lock
            with lock:
                counts["merchant_v9.unavailable"] += 1
    return result


def _classify(message, missed_only, payload, domain, subject, body, text):
    import os
    if not mail_jobs.enabled() and os.getenv("GMAIL_INTENT_SHADOW") == "1":
        from app.mail_intent import observe
        observe(payload.get("headers", []), domain, text)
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
    if credit and mail_jobs.enabled():
        names = re.findall(r"(?i)\bfor ([a-z][a-z0-9 .&'-]{1,50}?) refund (?:for )?order\b",body)
        if len(names)==1:
            draft.merchant=names[0]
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
    if not credit and not draft.merchant and domain in STORES and eligible_message(
        payload.get("headers", []), text, domain, STORES[domain], False
    ):
        draft.merchant = STORES[domain].title()
    if draft.initiated_on and (draft.initiated_on > posted or not re.search(
        r"\brefund\b(?:(?!\b(?:purchase|payment|shipment|delivery)\b)[^!?]){0,65}\b(?:initiated|processed)(?: on)?\s*:?\s*\d", text, re.I
    )):
        draft.initiated_on = None
    contextual=None if credit or not mail_jobs.enabled() else refund_evidence.amounts(text)
    if contextual and contextual['currency']=='INR':
        minor=contextual['minor']
        draft.amount=f'{minor//100}.{minor%100:02}' if minor%100 else str(minor//100)
        if domain in STORES and not draft.merchant:
            draft.merchant=STORES[domain].title()
    start = draft.initiated_on or posted
    order = ORDER.search(text)
    supported = evidence(text, draft.amount, draft.merchant, credit, ref)
    if contextual and contextual['currency']=='INR' and draft.merchant and not UNCERTAIN.search(text):
        supported=bool(len({v.upper() for v in ORDER.findall(text)})==1 and
                       (CONFIRMED.search(text) or refund_evidence.CONFIRM.search(text)))
    # Do not use shipping, purchase or cancellation dates as refund deadlines.
    due = draft.due if re.search(
        r"\b(?:refund|credited|reversal|amount)\b[^.!?]{0,55}\b(?:by|due|expected on)\s*:?\s*\d", text, re.I,
    ) else None
    if not re.search(r"\b(?:refund|credit(?:ed)?|reversal|amount)\b[^.!?]{0,90}\b\d{1,2}(?:\s*[-–]\s*\d{1,2})?\s*(?:(?:business|working)\s+)?days?\b", text, re.I):
        draft.timeline = None
    if due and due < start:
        due = None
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
        supported=supported,
        auto_safe=supported and eligible_message(payload.get("headers", []), text, domain, draft.merchant, credit),
        due=str(due or estimate(start, draft.timeline) or ""),
        due_estimated=not due and bool(draft.timeline),
        explicit_start=bool(draft.initiated_on),
        received_at_ms=int(message["internalDate"]),
        timeline=draft.timeline or "",
        start=start.isoformat(),
        status=draft.status if legacy else "Check details",
        timestamp=ts,
    )


def _gmail_get(client, path, params, *, allow_missing=False):
    # A restricted fields mask can leave no content on empty searches.
    # Retry once without that mask for the ID list only. Never advance the
    # cursor on a persistent decode failure or log URLs, IDs or mail bodies.
    kind = "message" if path.startswith("/messages/") else path[1:]
    for attempt in range(2):
        response = client.get(API + path, params=params)
        if allow_missing and response.status_code == 404:
            return None
        response.raise_for_status()
        try:
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("Invalid Gmail response")
            return data
        except ValueError:
            logging.getLogger(__name__).warning(
                "Invalid Gmail JSON endpoint=%s attempt=%d", kind, attempt + 1
            )
            if attempt:
                raise
            if path == "/messages":
                params = {k: v for k, v in params.items() if k != "fields"}


def discover(client, previous, now=None):
    now = int(now or time.time())
    cutoff = now - DAYS
    seen = {k: v for k, v in previous.get("seen", {}).items() if v >= cutoff}
    # Recheck legacy skips once, within the normal scan budget and retention window.
    retry = {k: v for k, v in previous.get("merchant_retry", {}).items() if v >= cutoff}
    if not previous.get("merchant_v2"):
        retry, seen = seen, {}
    items = [i for i in previous.get("items", []) if i["timestamp"] >= cutoff]
    # Re-read only previously suggested messages on upgrade. Old caches lack
    # source IDs on individual suggestions, so require a unique timestamp match.
    legacy_items = [i for i in items if "supported" not in i]
    if legacy_items:
        from collections import Counter
        counts = Counter(seen.values())
        stamps = {i["timestamp"] for i in legacy_items}
        seen = {k: v for k, v in seen.items() if v not in stamps or counts[v] != 1}
        items = [i for i in items if i.get("supported")]

    # History is only a change signal. Never fetch bodies for unrelated mail.
    # Capture the watermark before searching so concurrent arrivals are replayed.
    cursor = previous.get("history_id")
    checked = previous.get("full_check", 0)
    changed_ids=None
    incremental=False
    v13=mail_jobs.enabled()
    # Replay only the new notice rule for cached skips, never old recommendations.
    replay = previous.get("notice_replay", False)
    if v13 and previous.get("merchant_v2") and not previous.get("notice_v1") and not retry and seen:
        # Ask Gmail for matching IDs first so unrelated bodies stay cached.
        params = {"q": f'after:{cutoff} before:{now+1} -in:sent -in:drafts "back to" "merchant" "order" {{"amount returned" "refund amount" "amount refunded" "money returned" "reversal amount" "net refund"}}',
                  "maxResults": 500, "fields": "messages(id),nextPageToken,resultSizeEstimate"}
        for _ in range(10):
            page = _gmail_get(client, "/messages", params)
            for hit in page.get("messages", []):
                mid = hit["id"]
                if mid in seen:
                    retry[mid] = seen.pop(mid)
            if not page.get("nextPageToken"):
                break
            params["pageToken"] = page["nextPageToken"]
        replay = bool(retry)
    if cursor and not legacy_items and not retry and not previous.get("more") and now - checked < 86400:
        changes = _gmail_get(client, "/history", {
            "startHistoryId": cursor, "maxResults": 100 if v13 else 1,
            "fields": ("historyId,history(id,messagesAdded(message(id))),nextPageToken"
                       if v13 else "historyId,history(id),nextPageToken"),
        }, allow_missing=True)
        if changes is not None:
            if not changes.get("history") and not changes.get("nextPageToken"):
                return dict(seen=seen, items=items, more=False, read=0,
                            merchant_v2=True, notice_v1=v13, history_id=changes.get("historyId", cursor), full_check=checked)
            if v13 and not changes.get("nextPageToken") and changes.get("historyId"):
                added={m["message"]["id"] for h in changes.get("history",[])
                       for m in h.get("messagesAdded",[])}
                if added:
                    changed_ids=added
                    incremental=True
                    watermark=changes["historyId"]
    if not incremental:
        profile = _gmail_get(client, "/profile", {"fields": "historyId"})
        watermark = profile.get("historyId")
    # Never request full bodies from unfiltered history. Intersect added IDs with
    # Gmail's refund search. A stale cursor or paginated delta uses full search.
    query=QUERY
    if v13:
        from app.merchant_policy import SEARCH
        query=QUERY[:-1]+" "+SEARCH+"}"
    events=[]
    params = {
        "q": f"after:{cutoff} before:{now + 1} {query}",
        "maxResults": 500,
        "fields": "messages(id),nextPageToken,resultSizeEstimate",
    }
    read = 0
    more = False
    for page in range(10):
        resp = _gmail_get(client, "/messages", params)
        for item in resp.get("messages", []):
            mid = item["id"]
            if mid in seen or (incremental and mid not in changed_ids):
                continue
            if read >= MAX_READ:
                more = True
                break
            message = _gmail_get(
                client, "/messages/" + mid,
                {"format": "full", "fields": "internalDate,payload"},
                allow_missing=True,
            )
            if message is None:
                continue
            ts = int(message["internalDate"]) // 1000
            if ts < cutoff or ts > now:
                continue
            read += 1
            seen[mid] = ts
            try:
                recheck = retry.pop(mid, None) is not None
                if replay and recheck:
                    old = classify(message)
                    if not old or not old.get("review_notice"):
                        continue
                    candidate = old
                else:
                    candidate = classify(message, missed_only=recheck)
            except (
                ValueError,
                KeyError,
                ValidationError,
                HTTPException,
                RecursionError,
            ):
                continue
            if v13 and not (replay and recheck) and (candidate or not recheck):
                event=refund_evidence.event(message,mid,candidate)
                if event:
                    events.append(event)
                    if candidate and event.get("auto_safe"):
                        candidate.pop("review_notice", None)
            if not candidate or not candidate["supported"]:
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
        if incremental and changed_ids.issubset(seen):
            break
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
        merchant_v2=True, notice_v1=v13, notice_replay=replay and more, merchant_retry=retry if more else {},
        history_id=cursor if more else watermark,
        full_check=checked if incremental or more else now,
        **({"_events":events} if v13 else {}),
    )
