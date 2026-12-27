"""Local linguistic features shared by training and exported inference."""
import re

# Ordered by scope. A denial, question or future promise can contain
# the exact wording of a completed payment.
CUES = [
    ("negative", r"\b(?:rescinded|revoked|not|never|no|cannot|unable|fail\w*|declin\w*|deni\w*|reject\w*|unsuccessful|refused|voided|refund.{0,35}cancell?ed)\b"),
    ("advert", r"\b(?:save|voucher|cashback|promo\w*|offer|earn|bonus|refer|coupon|discount|up to|next (?:order|purchase)|get|spend|shop today|deal)\b"),
    ("uncertain", r"\b(?:report(?:ed|s)?|alleg\w*|said|claim\w*|investigating|checking|example|awaits|querymark|if|whether|may|might|could|can|pending|eligib\w*|subject to|waiting|ticket|says|support|how to|have we|have you|was your|was money|refund request|refund.{0,30}under review)\b"),
    ("future", r"\b(?:plan to|will|shall|expect\w*|scheduled|due|tomorrow|set to|going to)\b"),
    ("reverse", r"\b(?:reversal|reversed)\b"),
    ("deposit", r"\b(?:refund received|credited|credit|deposit\w*|posted to)\b"),
    ("outbound", r"\b(?:refunded|reimburs\w*|refund|returned money|money (?:was |has been )?returned|(?:sent|paid) money back)\b"),
    ("logistics", r"\b(?:return|pickup|courier|inspection|collected|warehouse|item received)\b"),
    ("shopping", r"\b(?:paid|paying|invoice|receipt|deducted|debited|payment|delivered|purchase|dispatched|parcel|package)\b"),
]
PATTERNS = [(name, re.compile(pattern)) for name,pattern in CUES]


def features(line):
    # Add an emphatic marker without feeding it to semantic inference.
    for name, pattern in PATTERNS:
        if pattern.search(line):
            return line + (" context" + name)*4
    return line


def context(text):
    """Exclude boilerplate only where its scope is explicit."""
    text = re.sub(r"\b(?:please )?do not reply(?: to this (?:message|email))?\b", " ", text, flags=re.I)
    text = re.sub(r"\b(?:questions|need help)\?\s*contact us\b", " ", text, flags=re.I)
    text = re.sub(r"\b(?:ticket|booking|subscription|order) (?:was )?(?:voided|cancelled|canceled)\b|\b(?:cancelled|canceled|voided) (?:ticket|booking|subscription|order)\b", " ", text, flags=re.I)
    text = re.sub(r"\b(?:read|see|view) (?:our |the )?refund policy\b", " ", text, flags=re.I)
    return re.sub(r"(?<=[.!;])\s*(?:it|the amount) will (?:reflect|appear|show) (?:within|in) \d+ (?:business )?(?:days?|hours?)\b", " ", text, flags=re.I)

def semantic_text(line):
    """Strip headers and reference placeholders for retrieval only."""
    line = line.replace("order code", "")
    line = re.sub(r"^(?:payment update|notification|transaction details|good news|hello|dear customer|hi there|refund confirmation) ", "", line)
    return " ".join(line.split())
