"""Build-time download only. Runtime never sends text to a third party."""
from pathlib import Path
import httpx
from app.merchant_shadow import REVISION, check

if __name__ == "__main__":
    root = Path("/srv/.local/merchant-v9")
    root.mkdir(parents=True, exist_ok=True)
    for name in ("tokenizer.json", "onnx/model_quantized.onnx"):
        url = f"https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/{REVISION}/{name}"
        path = root / Path(name).name
        with httpx.stream("GET", url, follow_redirects=True, timeout=120) as r:
            r.raise_for_status()
            with path.open("wb") as f:
                for chunk in r.iter_bytes():
                    f.write(chunk)
        check(path)
