"""Experimental Gmail intent scoring. No ledger writes or message persistence."""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re
from threading import Lock

import numpy as np
from app.mail_money import CASH, canonical, money
from app.mail_features import context, features, semantic_text

ARTIFACT = Path(__file__).with_name("mail_weights.npz")
LOCK = Lock()
ORDER = re.compile(r"\border(?:\s+(?:id|number|no\.?))?\s*[:#-]?\s*([a-z0-9][a-z0-9/-]{5,64})\b", re.I)
ACTION = re.compile(
    r"\bmoney (?:was |has been |is )?(?:refunded|returned to|reimbursed|refund issued)\b"
    r"|\b(?:refund|reimbursement) of money (?:has |is |was )?(?:now )?(?:been )?(?:now |successfully )?(?:complete|processed|issued|initiated)\b"
    r"|\brefund processed (?:successfully )?amount money\b"
    r"|\b(?:initiated|issued|processed|approved) (?:a |your |the )?(?:partial )?refund (?:of |for )?money\b"
    r"|\brefund(?: of)? money (?:has been |was |is )?(?:initiated|issued|processed|approved)\b"
    r"|\b(?:sent|paid) money back\b|\b(?:returned|refunded|reimbursed|reversed) money\b"
    r"|\b(?:refund|reimbursement) (?:initiated|issued|processed) for money\b", re.I)
BLOCK = re.compile(
    r"\b(?:if|when|once|not|never|no|may|could|pending|request\w*|eligib\w*|declin\w*|reject\w*|"
    r"denied|failed|unsuccessful|promotion|offer|cashback|policy|credit(?:ed)?|debited|"
    r"otp|verification|forwarded|original message|on behalf of|discount|up to|next purchase|"
    r"report(?:ed|s)?|alleg\w*|said|claim\w*|investigating|awaits|checking|plan to|cannot|unable|whether|shall|subject to|under review|customer says|ticket|dispute|"
    r"cancelled|canceled|voided|denied|recalled|rescinded|supposed|tomorrow|scheduled|"
    r"will|would|might|can|apply|example|sample)\b|[$?]|^\s*(?:re|fwd?):", re.I)


def normalize(text):
    text = canonical(text).lower().replace("’", "'").replace("?", " querymark ")
    text = text.replace("n't", " not").replace("'ll", " will").replace("'ve", " have")
    text = CASH.sub(" money ", ORDER.sub("order code", text))
    return " ".join(re.findall("[a-z]+", text))


@lru_cache(maxsize=1)
def load():
    with np.load(ARTIFACT, allow_pickle=False) as data:
        return {**data, "vocab": json.loads(str(data["vocab"]))}


def predict(line):
    model = load()
    words = features(line).split()
    tokens = words + [a+" "+b for a,b in zip(words, words[1:])]
    counts = Counter(model["vocab"][k] for k in tokens if k in model["vocab"])
    logits = model["bias"].copy()
    if counts:
        ids = list(counts)
        x = np.asarray(list(counts.values())) * model["idf"][ids]
        logits += model["coef"][:,ids] @ (x / np.linalg.norm(x))
    p = np.exp(logits - logits.max())
    idx = p.argmax()
    return str(model["labels"][idx]), float(p[idx]/p.sum())


def similarity(line):
    from app.embeddings import embed
    model = load()
    # Exact cosine search over a tiny, normalized, synthetic-only reference index.
    with LOCK:
        # Reference sentences omit transaction IDs. Remove the corresponding
        # placeholder from the query without changing the evidence checks.
        sentence = semantic_text(line)
        scores = model["vectors"] @ embed([sentence])[0]
    positive = model["reference_labels"] == "issued"
    return float(scores[positive].max() - scores[~positive].max())


@dataclass(frozen=True)
class Result:
    intent: str
    score: float
    decision: str
    merchant_domain: str = ""
    amount_minor: int = 0
    order: str = ""
    currency: str = ""

    @property
    def amount_paise(self):
        return self.amount_minor if self.currency=="INR" else 0


def evaluate(headers, domain, text):
    from app.automation import authenticated_sender
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", domain) or not authenticated_sender(headers, domain):
        return Result("unknown", 0, "unauthenticated")
    if len(text) > 4096:
        return Result("unknown", 0, "oversize")
    from app.mail_guard import WEIGHTS, predict_query
    arabic = re.search(r"[\u0621-\u064a]", CASH.sub("",canonical(text)))
    inquiry = re.search(r"\b(?:i|my|me|mine|where|why|how|when|please refund|request a refund|can you)\b",text,re.I)
    possible = (arabic or inquiry) and WEIGHTS.exists() and predict_query(text)>=0.5
    if arabic and possible:
        return Result("ambiguous",0,"possible_inquiry")
    if arabic:
        return Result("unknown",0,"unsupported_language")
    text = context(text)
    line = normalize(text)
    label, score = predict(line)
    if possible and label in ("issued","ambiguous"):
        return Result("ambiguous",0,"possible_inquiry")
    orders = {v.upper() for v in ORDER.findall(text) if re.search(r"\d", v)}
    amount = money(text)
    if (BLOCK.search(text) or BLOCK.search(line) or len(orders)!=1 or not amount or
            len(ORDER.findall(text))!=1 or not ACTION.search(line)):
        return Result(label, score, "insufficient")
    currency, minor = amount
    if label != "issued" or not np.isfinite(score) or score < 0.65:
        return Result(label, score, "uncertain")
    margin = similarity(line)
    if not np.isfinite(margin) or margin < 0.04:
        return Result(label, score, "disagreement")
    return Result(label, score, "candidate", domain, minor, orders.pop(), currency)


def observe(headers, domain, text):
    from app.operations import counts, lock
    try:
        result = evaluate(headers, domain, text)
        keys = ["decision."+result.decision, "intent."+result.intent]
    except Exception:
        # Missing model, corrupt artifacts or inference errors must not interrupt Gmail.
        keys = ["unavailable"]
    with lock:
        for key in keys:
            counts["gmail_shadow."+key] += 1
