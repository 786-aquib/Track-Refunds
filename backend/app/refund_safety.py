"""Lightweight exclusion checks for merchant mail only."""

import re

# Distinguish the action applied to a refund from a cancelled booking,
# and a promised refund from a delay in bank posting.
EXCLUSIONS = {
    "historical": r"^(?:re|fw|fwd):|transcript|forwarded|original message|you (?:said|wrote)|archive|previously|last (?:year|month)|\b20\d\d\b.{0,35}\b(?:ago|archive)|\b(?:example|sample|quoted|history|historical|recap)\b|[?؟]",
    "beneficiary": r"\b(?:seller|vendor|merchant account|other customer|another user|different customer|supplier|partner account|third party|retailer|driver's account)\b",
    "noncash": r"\b(?:gift card|points|bonus|promo|voucher|reward\w*|cashback|loyalty|coupon|goodwill|store credit|chargeback|otp|password|pin)\b",
    "invalidated": r"\b(?:withdrawn|retracted|revoked|rescinded|voided refund|disregard|mistake|in error|stopped|failed|denied|rejected|declined|unsuccessful|refused|nothing|never|unable|instead|rather than|incorrect|invalid|bounced|unsent|cancelled refund|no refund)\b|refund.{0,30}\b(?:cancelled|canceled|reversed|voided|recalled)\b|\bnot (?!reply|monitored)|\b(?:nicht|rechazó|annulé|annullato|abgebrochen|لم|فشلت|नहीं|असफल|nahi|não)\b|pas rembours",
    "unconfirmed": r"\b(?:pending|estimated?|conditional|provisional|awaiting|scheduled|eligible|if|once|after inspection|follows inspection|before approval|under review|proposed|policy|qualify|upon|yet to|expected|preparing|tomorrow|intend|expect|requested)\b|refund (?:request|approved|authori[sz]ed)|\b(?:will|may|might|could|should|would|to|can|we'll) (?:only |be |have )*(?:refund|issue|initiate|process|return|release|reimburse)\w*\b|\b(?:sera|demande|pendiente|mañana|wird|سيتم|سنرد|جाएगा)\b",
}
GUARDS = [(name, re.compile(expr, re.I)) for name, expr in EXCLUSIONS.items()]

CONFLICT = re.compile(
    r"(?i)\b(?:whether|confirm if|only after|subject to|requires? approval|ready for approval|"
    r"returned (?:it |the funds |the money )?to us|sent back to us|"
    r"blocked|on hold|paused|customer comment|customer said|quoted text|"
    r"please pay|collection fee|deducted|refund.{0,20}less the|"
    r"no hemos|todavía no|dès réception|antrag auf|pendiente)\b|[“”]"
)


def exclusion_reason(subject, body):
    """Reject conflicting evidence before a merchant event reaches the ledger."""
    text = " ".join((subject + " " + body).split())
    if CONFLICT.search(text):
        return "conflict"
    return next((reason for reason, pattern in GUARDS if pattern.search(text)), None)
