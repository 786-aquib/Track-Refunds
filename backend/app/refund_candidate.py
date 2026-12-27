"""Merchant issuance only. No settlement authority or model dependencies."""

from dataclasses import dataclass
import re
from app.mail_money import canonical, CASH, money
from app.refund_evidence import REFERENCE, amounts


@dataclass(frozen=True)
class Decision:
    reason: str
    order: str = ""
    minor: int = 0


from app.refund_safety import exclusion_reason

TOPIC = re.compile(
    r"refund|reimburs|revers|money back|paid back|rendu|المسترد|returned|back (?:to|in)|rembours|reembols|erstatt|zurück|رد مبلغ|استرد|أعدنا|रिफंड|वापस|wapas|rimbors|devolv",
    re.I,
)
ACTION = re.compile(r"""(?ix)
\b(?:processed|issued|initiated|sent|made|completed)\s+(?:(?:a|the|your|full|partial|our|you)\s+){0,4}refund\b|
\brefund(?:ed)?\b[^!?;]{0,90}\b(?:processed|issued|initiated|sent|complete[d]?|successful|deposited|gone\s+through)\b|
\b(?:refunded|reimbursed|amount\s+returned)\b|
\b(?:sent|paid|put|gone|transferred)\b.{0,52}\bback\s+(?:to|in)\b|
\b(?:reimbursement|payment|charge|amount)\b.{0,90}\b(?:completed|returned|reversed\s+successfully)\b|
\b(?:remboursé[eés]*|reembolsado|erstattet|zurückgezahlt|rimborsato|devolvimos)\b|
تم\s+رد\s+مبلغ|أعدنا\s+مبلغ|रिफंड\s+(?:जारी|पूरा|कर)|वापस\s+भेज\s+दिए""")
OTHER = re.compile(
    r"(?i)(?:paid|spent|charged|balance|price|purchase|total|fee|tax|cost|less|discount|deducted|savings|shipping|subtotal)\s*(?:of|is|:)?\s*$"
)


def decide(subject, body):
    raw = canonical(subject + ". " + body)
    if not body.strip() or len(raw) > 4096:
        return Decision("size")
    reason = exclusion_reason(subject, body)
    if reason:
        return Decision(reason)
    if re.search(
        r"(?i)\b(?:will|to|may|might) send (?:you )?(?:a |your )?refund|(?:was|is) not\b|refund.{0,18}(?:on hold|paused|blocked)|\b(?:would have|could have|had been|for illustration|demonstration)\b",
        raw,
    ):
        return Decision("uncertain")
    refs = {v.upper() for v in REFERENCE.findall(raw)}
    if len(refs) != 1 or len(next(iter(refs))) < 6:
        return Decision("reference")
    order = refs.pop()
    text = canonical(body)
    labelled = amounts(text)
    single = money(raw)
    if labelled:
        if len(CASH.findall(raw)) != len(CASH.findall(text)):
            return Decision("extra amount")
        currency, minor = labelled["currency"], labelled["minor"]
    elif single:
        currency, minor = single
        cash = CASH.search(text)
        if (
            not cash
            or OTHER.search(text[: cash.start()])
            or re.match(
                r"(?i)\s*(?:fee|cancellation fee|deduction|balance|charge|tax)\b",
                text[cash.end() :],
            )
        ):
            return Decision("other amount")
    else:
        return Decision("amount")
    if currency != "INR":
        return Decision("currency")
    if not TOPIC.search(text):
        return Decision("topic")
    action = ACTION.search(text)
    if action and not labelled:
        if not (
            cash.start() <= action.end() + 75 and cash.end() >= action.start() - 75
        ):
            return Decision("distance")
    if not action:
        return Decision("action")
    return Decision("issued", order, minor)
