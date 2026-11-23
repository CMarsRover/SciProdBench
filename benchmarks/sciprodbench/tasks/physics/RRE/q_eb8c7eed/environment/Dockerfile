# Physics Harbor template: base Linux Python image, no scientific stack.
# Inherited from harborformat/physics family Dockerfiles (q_c82e4892 etc.):
# python:3.12-slim, APT mirror args, build-essential / SSL / git.
# Intentionally does NOT pip-install numpy/pandas/scipy/torch — agent and
# solution/solve.sh install what they need.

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

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    PYTHONDONTWRITEBYTECODE=1 \
    APP=/app

# Codex CLI is baked in so Harbor skips its runtime npm install.
# 0.118.0 matches the relay-safe pin. The wrapper rewrites null reasoning.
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
    && mv /usr/local/bin/codex /usr/local/bin/codex.real
COPY codex-responses-proxy.py /usr/local/lib/codex-responses-proxy.py
COPY codex-wrapper.sh /usr/local/bin/codex-wrapper.sh
RUN install -m 0755 /usr/local/bin/codex-wrapper.sh /usr/local/bin/codex \
    && codex --version

COPY data/ /app/data/
RUN mkdir -p /app/coding /app/results /app/results/figures

CMD ["bash"]
