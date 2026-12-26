"""Public merchant descriptors only. No customer data is indexed in Qdrant."""

from uuid import NAMESPACE_URL, uuid5
from urllib.parse import urlsplit
import logging

import httpx
import numpy as np

from app.db import settings
from app.embeddings import embed

COLLECTION = "/collections/refundradar_aliases_minilm_v1"
ALIASES = {
    "amazon pay india": "amazon",
    "amzn marketplace": "amazon",
    "amazon seller services": "amazon",
    "fkrt online services": "flipkart",
    "flipkart internet": "flipkart",
    "bundl technologies": "swiggy",
    "swgy food order": "swiggy",
    "zomato online order": "zomato",
    "grofers india": "blinkit",
    "blink commerce": "blinkit",
    "myntra designs": "myntra",
    "indian railway catering and tourism corporation": "irctc",
    "mmt india": "makemytrip",
    "make my trip india": "makemytrip",
}


def connection():
    url = settings.qdrant_url
    if not url:
        raise ValueError("Set QDRANT_URL first")
    local = urlsplit(url).hostname in {"127.0.0.1", "localhost", "::1"}
    if not local and (not url.startswith("https://") or not settings.qdrant_api_key):
        raise ValueError("Remote Qdrant requires HTTPS and a key")
    headers = (
        {"api-key": settings.qdrant_api_key.get_secret_value()}
        if settings.qdrant_api_key
        else {}
    )
    return httpx.Client(
        base_url=url, headers=headers, timeout=3, trust_env=False
    ), local


def seed():
    client, _ = connection()
    with client:
        info = client.get(COLLECTION)
        if info.status_code == 404:
            client.put(
                COLLECTION, json={"vectors": {"size": 384, "distance": "Cosine"}}
            ).raise_for_status()
        else:
            info.raise_for_status()
        points = [
            {
                "id": str(uuid5(NAMESPACE_URL, "refundradar:" + label)),
                "vector": vector,
                "payload": {"label": label, "merchant": ALIASES[label]},
            }
            for label, vector in zip(ALIASES, embed(list(ALIASES)))
        ]
        client.put(
            COLLECTION + "/points", params={"wait": "true"}, json={"points": points}
        ).raise_for_status()


def lookup(vectors):
    if not settings.qdrant_url or not vectors:
        return {}
    try:
        client, local = connection()
        with client:
            if local:
                hits = []
                for offset in range(0, len(vectors), 64):
                    searches = [
                        {
                            "query": v,
                            "limit": 1,
                            "with_payload": True,
                            "score_threshold": 0.8,
                        }
                        for v in vectors[offset : offset + 64]
                    ]
                    result = (
                        client.post(
                            COLLECTION + "/points/query/batch",
                            json={"searches": searches},
                        )
                        .raise_for_status()
                        .json()["result"]
                    )
                    hits.extend(row["points"] for row in result)
                return {
                    i: ALIASES[row[0]["payload"]["label"]]
                    for i, row in enumerate(hits)
                    if row
                }
            # For cloud, bring the small public index to the API for scoring.
            # Even embedding queries derived from bank text stay on our server.
            points = (
                client.post(
                    COLLECTION + "/points/scroll",
                    json={"limit": 100, "with_payload": True, "with_vector": True},
                )
                .raise_for_status()
                .json()["result"]["points"]
            )
            if not points:
                return {}
            scores = np.array(vectors) @ np.array([p["vector"] for p in points]).T
            return {
                i: ALIASES[points[int(row.argmax())]["payload"]["label"]]
                for i, row in enumerate(scores)
                if row.max() >= 0.8
            }
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError):
        logging.getLogger("uvicorn.error").warning(
            "Merchant catalogue unavailable, continuing with pgvector"
        )
        return {}


if __name__ == "__main__":
    seed()
    print("Verified", len(lookup(embed(list(ALIASES)))), "merchant descriptors")
