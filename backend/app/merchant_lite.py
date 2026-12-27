"""Merchant Lite shadow only. Never returns a ledger action to the caller."""
import json
import re
import unicodedata
from collections import Counter
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from threading import Lock
import numpy as np
from app.mail_money import CASH, canonical, money

LOCK = Lock()
def normalized(text):
    text=unicodedata.normalize("NFC",text.casefold()).replace("’","'")
    text=re.sub(r"[\u064b-\u065f\u0640]","",text)
    return re.sub(r"\s+", " ", text).strip()
ACTION7=re.compile(
 r'\b(?:refund(?:ing|ed)?|reimburse\w*|chargeback|money back|sent .{0,30}back|credited to|returned .{0,45}(?:account|card|wallet)|back to your|paid back)\b'
 r'|erstatt|rückzahl|rücküberweis|zurückgezahlt|gutgeschrieben|zurückerstattet'
 r'|rembours|recrédit|rendu .{0,32}(?:prix|montant)|reversé'
 r'|reembols|reintegro|devolvimos|devuelto .{0,35}(?:dinero|cuenta|tarjeta|importe)'
 r'|إرجاع|تمت إعادة|استرجاع|المسترد|استرداد|استرجاع المبلغ|رد (?:كامل |جزء )?(?:رسوم|قيمة|مبلغ|المبلغ|ثمن|الأموال)|إعادة (?:رسوم|قيمة|المبلغ|الأموال)|أعدنا (?:لك|إليك)|(?:رجعنا|أرجعنا) لك|إرجاع (?:المبلغ|مبلغ|قيمة|رسوم)')
BAD=re.compile(
 r'\b(?:not|no|never|fail\w*|declined|denied|rejected|unable|could not|unsuccessful|rescinded|reversed|withdrawn|requested|request|review|pending|will (?:be )?(?:refund|issue|process)|can be|approved|eligible|policy|offer|guarantee|tell me|help|assistance|if|when|whether|how|you may|dispute|claim|reported)\b|[?؟¿]|n.t\b'
 r'|\b(?:wird|werden|nicht|antrag|angefordert|beantragt|abgelehnt|ausstehend|geprüft|fehlgeschlagen|storniert|sobald|prüfen|konnte|wenn|keine)\b'
 r'|\b(?:si|sera|serez|seront|demande|pas|jamais|refusé|attente|échoué|approuvé|annulé|pouvez|souhaitez|sous réserve)\b'
 r'|\b(?:rechazad\w*|cancelado|pendiente|solicitud|revisión|será|aprobad\w*|realizará|devolverá|cuando|reembolsará|enviará)\b'
 r'|طلب استرداد|قيد|رفض|فشل|بانتظار|المراجعة|تم قبول|تمت الموافقة|تعذر|سيتم|سنرد|إلغاء عملية|\b(?:إذا|هل|لن|لا|لم|سوف|عند)\b')
RETRACT=re.compile(r'correction:|rectification|korrektur|corrección|تصحيح|never sent|fehlgeschlagen|échoué|falló|revers(?:ed|al)|revoked|in error|rescinded|payment failed|transfer failed|rejected|declined|storniert|abgelehnt|annulé par|rechazad|cancelado por|فشل|تعذر|ألغيت|تم إلغاء (?:عملية الرد|الاسترداد)')
def prepare(t):
    s=normalized(canonical(t))
    s=re.sub(r'(?i)\b(?:please )?do not reply\b|\bif you did not (?:request|authorize|recognize) this (?:refund|payment|transaction)(?: and would like more information)?\b',' ',s)
    s=re.sub(r"\b(?:nr|no|nº|núm|ref)\.\s*", " ", s)
    s=CASH.sub(" ",s)
    s=re.sub(r'(?<!\w)#?(?=[\w-]*\d)[\w-]+',' ',s)
    s=re.sub(r'\s+',' ',s).strip()
    parts=[x.strip() for x in re.split(r'(?<=[.!;؟。])\s+|[•|]',s) if x.strip()]
    # Retain raw context for contradictory status updates elsewhere in the message.
    relevant=next((x for x in parts if ACTION7.search(x)),s)
    risk=bool(BAD.search(relevant) or RETRACT.search(s))
    notice=bool(ACTION7.search(relevant))
    completed=bool(re.search(r"\b(?:issued|received|processed|refunded|sent|returned|credited|reimbursed|initiated|erstattet|erhalten|bearbeitet|veranlasst|gutgeschrieben|reçu|effectué|remboursée?|traité|recibido|tramitado|procesado|emitido|reembolsado|تم|تمت|أعدنا)\b",relevant))
    return relevant,[notice and completed and not risk,risk,notice,notice and not risk,bool(RETRACT.search(s))]



@lru_cache(maxsize=1)
def load():
    with np.load(Path(__file__).with_name("merchant-lite.npz"), allow_pickle=False) as m:
        return {**m,"vocab":json.loads(str(m["vocab"]))}


def lexical(line, model):
    # Match sklearn char_wb with sublinear TF, including short padded words.
    counts = Counter()
    vocab = model["vocab"]
    for word in line.lower().split():
        padded = " " + word + " "
        for n in range(3, 6):
            for i in range(max(1, len(padded)-n+1)):
                idx = vocab.get(padded[i:i+n])
                if idx is not None:
                    counts[idx] += 1
            if n >= len(padded):
                break
    if not counts:
        return 0.
    ids = list(counts)
    x = (1 + np.log(list(counts.values()))) * model["idf"][ids]
    return x @ model["coef"][ids] / np.linalg.norm(x)



def score(text):
    line, hints = prepare(text)
    m = load()
    z = m["bias"] + lexical(line,m) + hints @ m["coef"][-len(hints):]
    return float(1 / (1 + np.exp(-z)))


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


def agrees(text, domain, candidate):

    if not (candidate and candidate.get("kind") == "refund" and candidate.get("auto_safe")
            and candidate.get("supported") and candidate.get("merchant")
            and candidate.get("sender") == domain and candidate.get("amount")):
        return False
    orders = ORDER.findall(text)
    return (len(orders) == 1 and orders[0].upper() == candidate.get("order")
            and bool(re.search(r"\d", orders[0])) and not BLOCK.search(text)
            and money(text) == ("INR", Decimal(candidate["amount"]) * 100))


def route(p, text, domain, candidate):
    if not np.isfinite(p) or not 0 <= p <= 1:
        return "unavailable"
    if p < .90:
        return "defer"
    _, hints = prepare(text)
    if hints[1] or not hints[2] or re.search(r"rejet[ée]|rechaz[óoa]", normalized(text)):
        return "blocked"
    if not agrees(text, domain, candidate):
        return "insufficient"
    return "would_add" if p >= .99 else "validated_only"


def observe(headers, domain, text, candidate):
    from app.automation import authenticated_sender
    from app.operations import counts, lock
    keys = []
    if not text.strip() or len(text) > 4096 or not authenticated_sender(headers, domain):
        keys.append("skipped")
    elif not LOCK.acquire(blocking=False):
        keys.append("busy")
    else:
        try:
            p = score(text)
            keys.append(route(p, text, domain, candidate))
            if np.isfinite(p):
                band = "high" if p >= .99 else "medium" if p >= .90 else "low"
                baseline = "supported" if candidate and candidate.get("supported") else "other"
                keys.append(band + "." + baseline)
        except Exception:
            keys.append("unavailable")
        finally:
            LOCK.release()
    with lock:
        for key in keys:
            counts["merchant_lite." + key] += 1
