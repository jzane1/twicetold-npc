# twicetold-npc API image, built FROM this repo by `docker compose up -d --build`.
# Never published as a prebuilt image (ruled): psycopg is LGPL-3.0-only, and
# redistribution stays the integrator's own packaging act, never this project's.
# Tag documents the version; digest fixes the base filesystem used by this build.
FROM python:3.14.7-slim-trixie@sha256:cad9a2c871761c413caa6fdd6441c783451e740a48aaeba60ae62a8b53525ef6

# HF_HOME is set here so the bake below and the runtime hit the SAME cache path.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/hf-cache

WORKDIR /app

# Exact versions and hashes include transitive dependencies and CPU-only torch.
# fastcoref is source-only upstream; build it with the pinned local build tools,
# never a separate build environment that silently resolves newer packages.
COPY requirements.txt requirements-build.txt ./
RUN python -m pip install --no-cache-dir -r requirements-build.txt \
    && python -m pip install --no-cache-dir --no-build-isolation -r requirements.txt \
    && python -m pip check

# Non-root before the bake: the cache lands owned by the runtime user with no
# layer-duplicating chown. The API is an unauthenticated network service.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /opt/hf-cache \
    && chown appuser:appuser /opt/hf-cache
USER appuser

# Copy only the asset loader here so application edits reuse this expensive layer.
# Resolve an immutable revision, verify every asset's SHA-256, then load by LOCAL
# path. No floating branch or automatic remote safetensors conversion is involved.
COPY app/nlp_assets.py app/nlp-model.json ./app/
RUN python -c "from fastcoref import FCoref; from app.nlp_assets import coref_snapshot; FCoref(model_name_or_path=coref_snapshot(), device='cpu')"

# From here on, including at runtime, the HuggingFace stack is hard-offline: a
# missing cache file raises loudly instead of downloading. AFTER the bake on
# purpose, so the bake itself is still allowed to fetch.
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1

# Layer 3: the application (changes often; never invalidates layers 1 and 2).
COPY app/ app/
COPY examples/ examples/
COPY db/ db/
COPY data/lexicons/ data/lexicons/
COPY ledger/index.html ledger/index.html
COPY LICENSE NOTICE ./

# app.config expects the gitignored .env AT /app/.env. The compose api service
# bind-mounts it read-only; it is dockerignored and must NEVER be COPY'd here.

EXPOSE 8000
# --host 0.0.0.0: loopback scoping happens at the compose port publish, not here.
# SelectorEventLoop in app.serve is a Windows workaround, harmless on Linux.
CMD ["python", "-m", "app.serve", "--host", "0.0.0.0"]
