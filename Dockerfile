FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /srv/backend
RUN pip install --no-cache-dir uv==0.13.0
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache
ENV PATH="/srv/backend/.venv/bin:$PATH"
COPY backend/app/embeddings.py ./app/
RUN --mount=type=bind,source=.,target=/build if [ -f /build/.local/minilm/model.onnx ]; then mkdir -p /srv/.local && cp -r /build/.local/minilm /srv/.local/; fi && python app/embeddings.py
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/* && tesseract --version
COPY backend/app/*.py ./app/
COPY backend/app/merchant-lite.npz ./app/
RUN python -c "from app.merchant_lite import score; assert score('Refund issued') > score('Order shipped')"
COPY backend/migrations/ ./migrations/
COPY backend/examples/sample-statement.pdf ./examples/
COPY backend/alembic.ini ./
USER 10001:10001
EXPOSE 8000
CMD ["sh","-c","if [ -n \"$RENDER\" ]; then python -m app.production || exit 1; fi; exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-access-log --limit-concurrency 8"]
