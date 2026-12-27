"""Merchant V9 shadow only. Never returns a ledger action to the caller."""
import hashlib
import json
import os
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
REVISION = "2c4055b12046f11709e9df2c122e59ffbdc2f900"
FILES = {
    "model_quantized.onnx": "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc",
    "tokenizer.json": "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441",
    "merchant-v9.npz": "95e71d1743a5ccba585d6eb82e240c710e643a742aec3bb71367c7bf4e43d446",
}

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


def check(path):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != FILES[path.name]:
            raise ValueError("V9 artifact mismatch")
    return str(path)


@lru_cache(maxsize=1)
def load():
    import onnxruntime as ort
    from tokenizers import Tokenizer
    root = Path(os.getenv("MERCHANT_V9_DIR", "/srv/.local/merchant-v9"))
    tok = Tokenizer.from_file(check(root / "tokenizer.json"))
    tok.enable_truncation(max_length=128)
    ort.disable_telemetry_events()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.enable_cpu_mem_arena = False
    session = ort.InferenceSession(check(root / "model_quantized.onnx"), opts,
                                   providers=["CPUExecutionProvider"])
    with np.load(check(Path(__file__).with_name("merchant-v9.npz")), allow_pickle=False) as m:
        return tok, session, {**m, "vocab": json.loads(str(m["vocab"]))}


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
    tok, session, m = load()
    ids = np.array([tok.encode(line).ids], dtype=np.int64)
    out = session.run(None, dict(input_ids=ids, attention_mask=np.ones_like(ids),
                                 token_type_ids=np.zeros_like(ids)))[0]
    vec = out[0].mean(axis=0, dtype=np.float64)
    vec = (vec / np.linalg.norm(vec)).astype("float32")
    n = len(m["idf"])
    a,b,c = m["weights"]
    z = (float(m["bias"]) + a * lexical(line, m)
         + b * (vec @ m["coef"][n:n+len(vec)]) + c * (hints @ m["coef"][n+len(vec):]))
    return float(1 / (1 + np.exp(-z)))


def agrees(text, domain, candidate):
    from app.mail_intent import ORDER, BLOCK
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
            counts["merchant_v9." + key] += 1
