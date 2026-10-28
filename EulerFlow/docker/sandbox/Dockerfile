# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0
#
# EulerFlow local Docker sandbox image.
# Scope: data analysis + bioinformatics computation environment for compute-worker.
# Mirrors the runtime contract of the E2B-backed sandbox so compute-worker prompts
# do not change between backends.
#
# Build:
#   ./docker/sandbox/build.sh
# Or:
#   docker build -t eulerflow-sandbox:latest docker/sandbox

FROM python:3.11-slim

ARG APT_MIRROR=https://deb.debian.org/debian
ARG APT_SECURITY_MIRROR=https://deb.debian.org/debian-security

# ─────────────────────────────────────────────
# System layer
#   - build-essential / libgomp1: scientific wheels and OpenMP runtime
#   - lib{bz2,lzma,curl,ssl}-dev + zlib1g-dev: pysam / htslib build & runtime
#   - bedtools: pybedtools shells out to this binary
#   - fonts-dejavu-core: matplotlib glyph coverage in PNG artifacts
# ─────────────────────────────────────────────
RUN sed -i \
        -e "s|http://deb.debian.org/debian-security|${APT_SECURITY_MIRROR}|g" \
        -e "s|http://deb.debian.org/debian|${APT_MIRROR}|g" \
        /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends \
        wget curl ca-certificates git \
        build-essential \
        libgomp1 \
        fonts-dejavu-core \
        libbz2-dev liblzma-dev zlib1g-dev libcurl4-openssl-dev libssl-dev \
        bedtools \
    && rm -rf /var/lib/apt/lists/*

# Non-root user; align with E2B sandbox convention of /home/user
RUN useradd -m -u 1000 user
USER user
WORKDIR /home/user
ENV PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg

# ─────────────────────────────────────────────
# Python layer (split for build-cache friendliness)
# ─────────────────────────────────────────────
# Kernel transport (must-have for compute-worker run_python_code)
RUN pip install --no-cache-dir --user \
        "jupyter_kernel_gateway==2.5.*" \
        ipykernel

# Data analysis core
RUN pip install --no-cache-dir --user \
        numpy pandas pyarrow \
        scipy statsmodels scikit-learn \
        matplotlib seaborn plotly \
        networkx \
        tabulate openpyxl

# IO / network helpers (compute-worker may fetch CSV/JSON/HTML inside sandbox)
RUN pip install --no-cache-dir --user \
        requests httpx beautifulsoup4 lxml

# Bioinformatics
RUN pip install --no-cache-dir --user \
        biopython pyfaidx pysam pybedtools gseapy

EXPOSE 8888

# Kernel Gateway is configured via KG_* env vars rather than CLI flags
# because traitlets bool parsing on CLI is finicky (esp. inside JSON-form
# CMD arrays). Env vars are unambiguous and match kernel_gateway's documented
# config interface.
#
# Auth/XSRF rationale (kernel_gateway 2.5+ defaults are too strict for local use):
#   KG_AUTH_TOKEN=""          disable token auth (container is bound to 127.0.0.1)
#   KG_LIST_KERNELS=True      allow GET /api/kernels for adoption + health probe
#   KG_ALLOW_CREDENTIALS=true needed when allow_origin=* with auth disabled
ENV KG_IP=0.0.0.0 \
    KG_PORT=8888 \
    KG_API=kernel_gateway.jupyter_websocket \
    KG_ALLOW_ORIGIN=* \
    KG_ALLOW_CREDENTIALS=true \
    KG_AUTH_TOKEN= \
    KG_LIST_KERNELS=True

CMD ["jupyter", "kernelgateway"]
