# ---- Stage 1: build the web UI. Node is only needed here, so it does not end up in the final image.
FROM node:22-slim AS ui
WORKDIR /ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci
COPY ui/ ./
RUN npm run build

# ---- Stage 2: the Python app, which serves the API and the built UI.
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY config.yaml ./
COPY src/ src/
COPY data/ data/
COPY evals/ evals/
COPY --from=ui /ui/dist ui/dist

# The fake company database needs no model, so it is built into the image.
RUN python -m src.accountant.seed

EXPOSE 8000
# The search index needs the embedding model, so it is built on the first start and kept in a volume.
CMD ["sh", "-c", "[ -f data/index/chunks.json ] || python -m src.librarian.ingest; exec python -m src.serve --no-build --host 0.0.0.0"]
