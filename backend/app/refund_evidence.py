"""Bounded extraction of refund amounts. Never convert a purchase total into a refund."""

import re
from app.mail_money import CASH, MARKER, canonical, money

FUTURE = re.compile(
    r"\b(?:will|would|should|can|may|could|might)\s+(?:only\s+)?(?:be\s+)?"
    r"(?:initiated|issued|processed|refunded|issue|process|initiate|refund)\b"
    r"|\b(?:not|never)\s+(?:yet\s+)?(?:been\s+)?(?:issued|processed|initiated|refunded)\b"
    r"|\b(?:after inspection|pending approval|refund requested|refund request|correction|voided|revoked)\b",
    re.I,
)
PURCHASE = re.compile(
    r"(?:original (?:order |purchase )?(?:amount|price|total)|order total|purchase total)\s*[:=-]?\s*$",
    re.I,
)
REFUND = re.compile(
    r"(?:refund (?:issued|initiated|processed) for order #?[a-z0-9/-]{6,64} for|refund(?: amount| of|ed)?|amount (?:refunded|returned)|refund (?:issued|processed|initiated)(?: for)?)\s*[:=-]?\s*$",
    re.I,
)
AFTER = re.compile(r"^\s*(?:has been |was |is )?refunded\b", re.I)
CONFIRM = re.compile(
    r"\b(?:refund (?:has been |was |is )?(?:issued|processed|initiated)|(?:issued|processed|initiated) (?:a |your )?(?:partial )?refund)\b",
    re.I,
)
REFERENCE = re.compile(
    r"(?i)\b(?:order|booking|invoice|trip|reservation|pedido|commande|bestellung|الطلب|للطلب)\s*(?:id|number|no\.?|reference)?\s*[:#-]?\s*#?((?=[a-z0-9/-]*\d)[a-z0-9][a-z0-9/-]{4,63})\b"
)


def amounts(text):
    text = canonical(text)
    if (
        len(text) > 4096
        or FUTURE.search(text)
        or re.search(
            r"(?i)\b(?:CAD|AUD|JPY|KWD|BHD|SGD|NZD|CHF|QAR)\b|[$¥]|[-+−]\s*(?:\d|INR|EUR|AED|₹)",
            text,
        )
    ):
        return None
    matches = list(CASH.finditer(text))
    if not 1 <= len(matches) <= 2 or len(MARKER.findall(text)) != len(matches):
        return None
    refund = purchase = None
    for m in matches:
        value = money(m.group())
        if not value:
            return None
        before = text[max(0, m.start() - 150) : m.start()]
        after = text[m.end() : m.end() + 35]
        if PURCHASE.search(before):
            if purchase or AFTER.search(after):
                return None
            purchase = value
        elif (
            REFUND.search(before)
            or AFTER.match(after)
            or (
                CONFIRM.search(before)
                and re.search(r"(?i)\bamount\s*:\s*$", before)
                and not re.search(
                    r"(?i)\b(?:fee|balance|charged|total|price|purchase|discount|paid|tax)\b",
                    before[CONFIRM.search(before).end() :],
                )
            )
        ):
            if refund:
                return None
            refund = value
        else:
            return None
    if not refund or (
        purchase and (refund[0] != purchase[0] or refund[1] > purchase[1])
    ):
        return None
    return dict(
        currency=refund[0],
        minor=refund[1],
        purchase_minor=purchase[1] if purchase else None,
    )


def event(message, mid, item):
    """Keep structured data only. Unfamiliar senders can supply hints, never settle."""
    from email.utils import parseaddr
    from app.automation import authenticated_sender
    from app.mail_reader import content

    payload = message["payload"]
    headers = payload.get("headers", [])
    fields = {h["name"].lower(): h["value"] for h in headers}
    domain = parseaddr(fields.get("from", ""))[1].rpartition("@")[2].lower()
    if not domain or not authenticated_sender(headers, domain):
        return None
    from app.automation import BANKS
    from app.merchant_policy import merchant_event

    if sum(h["name"].lower() == "from" for h in headers) != 1:
        return None
    subject, detail = fields.get("subject", ""), content(payload)
    body = subject + " " + detail
    if (
        len(body) > 4096
        or FUTURE.search(body)
        or re.search(r"(?i)\b(otp|verification code|refund scam)\b", body)
    ):
        return None
    if domain not in BANKS:
        return merchant_event(
            mid,
            domain,
            subject,
            detail,
            fields["from"],
            int(message["internalDate"]),
            item,
        )
    if not item or item.get("kind") != "credit" or not item.get("supported"):
        return None
    parsed = money(body)
    from decimal import Decimal

    if not parsed or parsed[:2] != ("INR", int(Decimal(item["amount"]) * 100)):
        return None
    ids = re.findall(r"(?i)\b(?:UTR|RRN|ARN)\s*[:#-]?\s*([\w/-]+)", body)
    if len(ids) != 1 or ids[0].upper() != item["reference"]:
        return None
    return dict(item, source_id=mid, currency="INR")
