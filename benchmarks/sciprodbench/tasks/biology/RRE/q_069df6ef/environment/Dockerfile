# Physics Harbor template: base Linux Python image, no scientific stack.
# Inherited from harborformat/physics family Dockerfiles (q_c82e4892 etc.):
# python:3.12-slim, APT mirror args, build-essential / SSL / git.
# Intentionally does NOT pip-install numpy/pandas/scipy — agent and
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

COPY data/ /app/data/
RUN mkdir -p /app/coding /app/results /app/results/figures

CMD ["bash"]
