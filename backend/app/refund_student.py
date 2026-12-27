"""Small, local estimate of refund intent. No approval authority."""

from functools import lru_cache
from pathlib import Path
import re
import zlib
import numpy as np


def features(s):
    text = " ".join(re.findall(r"[^\W\d_]+", s.casefold()))
    counts = np.zeros(32768, dtype=np.float32)
    for word in text.split():
        token = " " + word + " "
        for n in (3, 4, 5):
            for i in range(max(1, len(token) - n + 1)):
                counts[zlib.crc32(token[i : i + n].encode()) % len(counts)] += 1
    return counts / max(1.0, float(np.linalg.norm(counts)))


@lru_cache(maxsize=1)
def load():
    return np.load(Path(__file__).with_name("refund_student.npy"), allow_pickle=False)


def score(s):
    return float(0.5 + features(s) @ load())
