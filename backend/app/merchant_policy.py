"""One merchant decision for opt-in reconciliation. No model can settle a credit."""

import re
import os
from datetime import datetime
from email.utils import parseaddr
from uuid import uuid4
from zoneinfo import ZoneInfo
from app.mail_money import canonical, money
from app.refund_student import score
from app.refund_safety import exclusion_reason

# These hosts authenticate individual mailboxes, not merchant identities.
PERSONAL = {
    "gmail.com",
    "googlemail.com",
    "outlook.com",
    "live.com",
    "hotmail.com",
    "icloud.com",
    "yahoo.com",
    "proton.me",
    "protonmail.com",
    "mail.com",
    "aol.com",
}
SEARCH = """reimbursed reimbursement "sent back" "back to your" "back in your wallet" "paid back" reembolso reembolsado devolución remboursement remboursé remboursée rückerstattung erstattet zurückgezahlt استرداد المسترد "رد مبلغ" "أعدنا لك" "أعدنا إليك" rückzahlung recrédité devolvimos रिफंड रिफ़ंड"""
BLOCK = re.compile(r"""(?ix)
    \b(?:otp|password|claim|failed|denied|rejected|recalled|unsuccessful|refused|declined|debited|
    requested|request|policy|eligible|eligibility|promo|cashback|voucher|reward|discount|refundable|
    dispute|pending|provisional|reviewing|contemplating|whether|subsequently|reported|cancelled|canceled|correction|voided|revoked|
    reversal\s+of\s+(?:your\s+)?refund|refund\s+(?:was\s+)?reversed|quoted|scam|never|not|no|
    if|once|when|may|might|can|could|would|should|will|scheduled|awaiting|planned|expects?|tomorrow|
    original\s+message|forwarded\s+message|please\s+refund|to\s+be\s+(?:initiated|issued|processed)|
    abgelehnt|beantragt|storniert|wird|werden|nicht|attente|refusé|sera|demande|rejeté|annulé|
    rechazada|rechazado|pendiente|solicitud|anulado|anulada|لم|تعذر|رفض|سيتم|سنرد|هل|لن|سوف|طلب\s+استرداد)\b|[?؟¿]""")
ACTION = re.compile(r"""(?ix)
    \b(?:refund(?:\s+of\b(?:[^.!?]|\.(?=\d)){1,95}|\s+for\b[^.!?]{1,80})?\s+(?:(?:has\s+been|was|is|successfully)\s+)?(?:issued|processed|initiated|sent|completed)|
    (?:issued|processed|initiated|sent)\s+(?:(?:a|your|the|partial|full)\s+){0,3}refund|
    refunded|reimbursed|(?:sent|put|paid)\s+.{1,40}?\s+back\s+(?:to|in)|
    (?:payment|charge)\s+.{1,90}?\s+(?:was|has\s+been)\s+reversed\s+successfully|
    remboursements?\b.{0,45}\beffectué|remboursé|remboursée|reembolsado|enviado\s+un\s+reembolso|
    rückerstattung\b.{0,75}\büberwiesen|erstattet|zurückerstattet|zurückgezahlt|تم\s+رد\s+مبلغ|أعدنا\s+(?:لك|إليك)|تم\s+إصدار\s+استرداد|
    rückzahlung\b.{0,75}\berfolgt|recrédité|devolvimos)\b""")
TOPIC = re.compile(
    r"(?i)refund|reimburs|reversal|reversed|money back|returned|sent back|rembours|reembols|erstatt|استرداد|रिफंड"
)
RESPONSE = re.compile(r"(?i)^\s*(?:re|fw|fwd|aw|tr)\s*:")
FOOTER = re.compile(r"(?i)\b(?:please )?do not reply[.!]?\s*$")


def blocked(subject, body):
    text = FOOTER.sub("", subject + " " + body)
    text = re.sub(r"https?://[^\s]+", " ", text)
    # A delay after issuance can describe bank posting, not future issuance.
    text = re.sub(r"(?i)\b(?:will|should|may) be credited (?:to |within )", " ", text)
    return bool(RESPONSE.search(subject) or BLOCK.search(text))


def identity(sender, domain):
    from app.automation import STORES, BANKS

    if (
        domain in BANKS
        or domain in PERSONAL
        or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", domain)
    ):
        return None
    if domain in STORES:
        return STORES[domain].title()
    name = parseaddr(sender)[0].strip()
    token = re.sub("[^a-z0-9]", "", name.casefold())
    # Avoid confused display names, including a known brand on a lookalike domain.
    parts = domain.split(".")
    base = (
        parts[-3]
        if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "net")
        else parts[-2]
    )
    if (
        len(token) < 3
        or len(name) > 60
        or token in STORES.values()
        or token != base.replace("-", "")
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 &.'-]+", name)
    ):
        return None
    return name


def intent(subject, body):
    """Separate language recognition from permission to post money."""
    if blocked(subject, body) or re.search(
        r"(?i)\brefund(?:ed)?\b.{0,90}\breversed\b", subject + " " + body
    ):
        return None
    if ACTION.search(body):
        return "explicit"
    if TOPIC.search(body) and score(body) >= 0.70:
        return "possible"
    return None


def merchant_event(mid, domain, subject, body, sender, received, prior):
    from app.refund_evidence import amounts

    if os.getenv("GMAIL_V16") == "1":
        from app.refund_candidate import decide

        decision = decide(subject, body)
        name = identity(sender, domain)
        if name and decision.minor:
            order = decision.order
            values = amounts(body) or dict(
                currency="INR", minor=decision.minor, purchase_minor=None
            )
            event = dict(
                source_id=mid,
                sender=domain,
                received_at_ms=received,
                order=order,
                intent="explicit",
                **values,
            )
            return _issued(event, name, prior)
    return _legacy(mid, domain, subject, body, sender, received, prior)


def _legacy(mid, domain, subject, body, sender, received, prior):
    from app.refund_evidence import REFERENCE, amounts

    raw = canonical(subject + " " + body)
    decision = intent(subject, body)
    if not decision:
        return None
    refs = {x.upper() for x in REFERENCE.findall(raw)}
    order = next(iter(refs)) if len(refs) == 1 else ""
    values = amounts(raw)
    action = decision == "explicit"
    # The fallback is for semantically clear paraphrases with a single amount.
    single = money(raw)
    if not values and single:
        values = dict(currency=single[0], minor=single[1], purchase_minor=None)
    if not values:
        return None
    name = identity(sender, domain)
    event = dict(
        source_id=mid,
        kind="evidence",
        sender=domain,
        order=order or None,
        received_at_ms=received,
        auto_safe=False,
        intent=decision,
        **values,
    )
    # Weak detections stay in the encrypted history. Require a concrete action
    # and local amount evidence even when the distilled score is high.
    if not (action and name and values["currency"] == "INR" and 6 <= len(order) <= 100):
        return event
    if not amounts(body):
        from app.mail_money import CASH

        cash = CASH.search(canonical(body))
        if not single or not cash:
            return event
        # For paraphrases, only accept an amount grammatically attached
        # to the action. A nearby fee or purchase price is insufficient.
        left = canonical(body)[: cash.start()]
        if re.search(r"(?i)\b(?:sent|put|paid)\s*$", left) and not re.match(
            r"(?i)\s+back (?:to|in)\b", canonical(body)[cash.end() :]
        ):
            return event
        if not re.search(
            r"(?i)\b(?:sent|put|paid|reimbursed|refunded(?: to (?:your )?payment method)?|(?:ticket fare|payment|charge) of)\s*:?\s*$",
            left,
        ):
            return event
        if re.search(
            r"(?i)\b(?:balance|original price|order total|purchase total|fees?|discount|tax|charged|shipping)\b",
            body,
        ):
            return event
    if exclusion_reason(subject, body):
        return event
    return _issued(event, name, prior)


def _issued(event, name, prior):
    received = event["received_at_ms"]
    order = event["order"]
    minor = event["minor"]
    day = (
        datetime.fromtimestamp(received / 1000, ZoneInfo("Asia/Kolkata"))
        .date()
        .isoformat()
    )
    matching = (
        prior
        and prior.get("kind") == "refund"
        and prior.get("order") == order
        and prior.get("amount")
        and prior.get("supported")
    )
    event.update(
        kind="refund",
        id=prior["id"] if matching else str(uuid4()),
        merchant=name,
        reference=order,
        amount=f"{minor // 100}.{minor % 100:02}",
        supported=True,
        auto_safe=True,
        timestamp=received // 1000,
        date=day,
        start=prior["start"] if matching else day,
        due=prior.get("due", "") if matching else "",
    )
    return event
