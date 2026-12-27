"""Optional local-only query detector. Never authorizes a refund."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import json
import math
import re
import numpy as np

WEIGHTS = Path(__file__).resolve().parents[2]/".local/maildata/query_guard.npz"


def clean(text):
    text = re.sub(r"[\u064b-\u065f\u0640]", "", text.casefold())
    return " ".join(re.findall(r"[a-z]+|[\u0621-\u064a]+",text))


@lru_cache(maxsize=1)
def load():
    with np.load(WEIGHTS,allow_pickle=False) as data:
        return {**data,"vocab":json.loads(str(data["vocab"]))}


def predict_query(text):
    m = load()
    counts = Counter()
    for word in clean(text).split():
        padded = " "+word+" "
        for n in range(3,6):
            for j in range(max(1,len(padded)-n+1)):
                idx = m["vocab"].get(padded[j:j+n])
                if idx is not None:
                    counts[idx] += 1
            if len(padded)<=n:
                break
    z = float(m["bias"])
    if counts:
        ids = list(counts)
        x = np.asarray(list(counts.values()))*m["idf"][ids]
        z += m["coef"][ids] @ (x/np.linalg.norm(x))
    return 1/(1+math.exp(-z))
