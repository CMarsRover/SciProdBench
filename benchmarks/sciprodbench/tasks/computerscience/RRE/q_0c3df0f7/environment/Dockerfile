# q_0c3df0f7 runtime image.
# numpy/pandas/scipy/networkx/matplotlib/pytest are baked in so the
# sandbox can run with allow_internet=false. The paper's public
# implementation is not in this image: the Code Ocean capsule is not
# downloadable from here, and no public git tree was found. Do not copy
# solution/oracle.py or precomputed result tables into this image.

FROM python:3.12-slim

ARG APT_MIRROR=https://deb.debian.org/debian
ARG APT_SECURITY_MIRROR=https://deb.debian.org/debian-security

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
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN python3 -m pip install --no-cache-dir --upgrade pip \
    && python3 -m pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    PYTHONDONTWRITEBYTECODE=1 \
    APP=/app \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Codex CLI is baked in so the harness does not apt/npm-install at runtime.
# 0.118.0 matches the relay-safe pin used by the existing Harbor jobs.
RUN arch="$(dpkg --print-architecture)" \
    && case "$arch" in \
         amd64) nodearch=x64 ;; \
         arm64) nodearch=arm64 ;; \
         *) echo "unsupported arch: $arch" >&2; exit 1 ;; \
       esac \
    && curl -fsSL "https://nodejs.org/dist/v22.21.0/node-v22.21.0-linux-${nodearch}.tar.xz" -o /tmp/node.tar.xz \
    && tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 \
    && rm /tmp/node.tar.xz \
    && npm install -g @openai/codex@0.118.0 \
    && codex --version \
    && command -v node \
    && command -v codex

COPY codex-responses-proxy.py /usr/local/lib/codex-responses-proxy.py
COPY codex-wrapper.sh /usr/local/bin/codex-wrapper.sh
# Codex 0.118 talks WebSocket and sends reasoning=null. This relay rejects both,
# so the wrapper sends those calls through the local HTTP rewriter.
RUN mv /usr/local/bin/codex /usr/local/bin/codex.real \
    && install -m 0755 /usr/local/bin/codex-wrapper.sh /usr/local/bin/codex \
    && codex --version

COPY data/ /app/data/
RUN mkdir -p /app/coding /app/results /app/results/figures

CMD ["bash"]
