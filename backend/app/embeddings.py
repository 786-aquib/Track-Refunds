"""Local 384-dimensional MiniLM embeddings. No inference-time downloads."""

from functools import lru_cache
from pathlib import Path
import hashlib
import numpy as np

ROOT = Path(__file__).resolve().parents[2] / ".local" / "minilm"
BASE = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9/"
FILES = {
    "model.onnx": (
        "onnx/model_quantized.onnx",
        "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1",
    ),
    "tokenizer.json": (
        "tokenizer.json",
        "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
    ),
}


def valid(path, digest):
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest


@lru_cache(maxsize=1)
def model():
    if not all(valid(ROOT / name, digest) for name, (_, digest) in FILES.items()):
        raise FileNotFoundError(
            "Run backend/.venv/bin/python backend/app/embeddings.py"
        )
    import onnxruntime as ort
    from tokenizers import Tokenizer

    ort.disable_telemetry_events()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    tok = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tok.enable_truncation(max_length=64)
    tok.enable_padding()
    return tok, ort.InferenceSession(
        str(ROOT / "model.onnx"), opts, providers=["CPUExecutionProvider"]
    )


def embed(labels):
    tok, session = model()
    vectors = []
    for i in range(0, len(labels), 32):
        batch = tok.encode_batch(labels[i : i + 32])
        ids = np.array([item.ids for item in batch], dtype=np.int64)
        mask = np.array([item.attention_mask for item in batch], dtype=np.int64)
        hidden = session.run(
            None,
            {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
            },
        )[0]
        pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(
            axis=1, keepdims=True
        )
        vectors.extend(
            (pooled / np.linalg.norm(pooled, axis=1, keepdims=True)).tolist()
        )
    return vectors


if __name__ == "__main__":
    import httpx

    ROOT.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in FILES.items():
        if not valid(ROOT / name, digest):
            blob = (
                httpx.get(BASE + url, follow_redirects=True, timeout=120)
                .raise_for_status()
                .content
            )
            if hashlib.sha256(blob).hexdigest() != digest:
                raise ValueError("Unexpected model checksum")
            (ROOT / name).write_bytes(blob)
    print("Embedding dimensions:", len(embed(["test"])[0]))
