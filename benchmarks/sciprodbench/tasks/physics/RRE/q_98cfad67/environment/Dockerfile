# Reproducible repo-level MLS-Bench environment.
# The OCI index and upstream source archive are both content-addressed.
FROM python:3.12-slim@sha256:7a8b475003c4fe15a2cd4e55e5cfc2f3560bdc9333d624f24cdd6d4340fd7a17

ARG TORCHVISION_COMMIT=7a9db90e9aadea3e3e1fec35969601167e9efd4f
ARG TORCHVISION_TARBALL_SHA256=b99753e25ac7b43d37d423d45cbcc9a478ae23dff71059f6195dfd80f46438b4
ARG TORCH_VERSION=2.9.0
ARG TORCHVISION_VERSION=0.24.0

LABEL org.opencontainers.image.source="https://github.com/pytorch/vision" \
      org.opencontainers.image.revision="${TORCHVISION_COMMIT}" \
      org.mlsbench.task="seti-vgg16-training-strategy" \
      org.mlsbench.base.index.digest="sha256:7a8b475003c4fe15a2cd4e55e5cfc2f3560bdc9333d624f24cdd6d4340fd7a17"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates curl git libgomp1 libjpeg62-turbo libpng16-16 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -L --fail --retry 3 \
        "https://github.com/pytorch/vision/archive/${TORCHVISION_COMMIT}.tar.gz" \
        -o /tmp/torchvision.tar.gz \
    && echo "${TORCHVISION_TARBALL_SHA256}  /tmp/torchvision.tar.gz" | sha256sum -c - \
    && mkdir -p /workspace/torchvision \
    && tar -xzf /tmp/torchvision.tar.gz \
        --strip-components=1 -C /workspace/torchvision \
    && rm /tmp/torchvision.tar.gz \
    && printf '{"commit":"%s","tarball_sha256":"%s"}\n' \
        "${TORCHVISION_COMMIT}" "${TORCHVISION_TARBALL_SHA256}" \
        > /workspace/torchvision/.mlsbench-source.json

COPY requirements.txt /workspace/requirements.lock
RUN python -m pip install --no-cache-dir -r /workspace/requirements.lock \
    && python -m pip install --no-cache-dir \
        --index-url https://download.pytorch.org/whl/cpu \
        "torch==${TORCH_VERSION}" "torchvision==${TORCHVISION_VERSION}"

COPY _scaffold/torchvision/references/seti_mls/data/dataset_card.json /workspace/torchvision/references/seti_mls/data/dataset_card.json
COPY _scaffold/torchvision/references/seti_mls/data/subset_manifest.csv /workspace/torchvision/references/seti_mls/data/subset_manifest.csv
COPY _scaffold/torchvision/references/seti_mls/data/visible_dev.npz /workspace/torchvision/references/seti_mls/data/visible_dev.npz
COPY _scaffold/torchvision/references/seti_mls/ /workspace/torchvision/references/seti_mls/
COPY _scaffold/environment_manifest.json /workspace/environment_manifest.json
COPY _scaffold/verify_environment.py /workspace/verify_environment.py

RUN python -c "import sys; from pathlib import Path; sys.path.insert(0, '/workspace'); from verify_environment import repository_tree_sha256; root=Path('/workspace/torchvision'); (root/'.mlsbench-tree.sha256').write_text(repository_tree_sha256(root)+'\n')" \
    && python /workspace/verify_environment.py \
    && mkdir -p /workspace/results \
    && chmod -R a-w /workspace/torchvision \
    && chmod u+w /workspace/torchvision/references/seti_mls/custom_training.py

WORKDIR /workspace/torchvision
CMD ["bash"]
