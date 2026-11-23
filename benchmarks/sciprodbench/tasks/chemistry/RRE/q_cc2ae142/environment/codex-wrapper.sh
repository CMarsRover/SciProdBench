#!/bin/sh
# Point Codex 0.118 at the local Responses proxy before exec.
# `codex --version` and other subcommands pass through unchanged.
set -eu
REAL=/usr/local/bin/codex.real

if [ "${1:-}" = "exec" ] && [ -n "${OPENAI_BASE_URL:-}" ]; then
  if ! python3 -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:18765/health", timeout=0.5)' >/dev/null 2>&1; then
    python3 /usr/local/lib/codex-responses-proxy.py >/tmp/codex-proxy.log 2>&1 &
    i=0
    while [ "$i" -lt 50 ]; do
      if python3 -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:18765/health", timeout=0.5)' >/dev/null 2>&1; then
        break
      fi
      i=$((i + 1))
      sleep 0.1
    done
  fi
  if [ -n "${CODEX_HOME:-}" ]; then
    mkdir -p "$CODEX_HOME"
    cfg="$CODEX_HOME/config.toml"
    touch "$cfg"
    if grep -q '^openai_base_url' "$cfg"; then
      sed -i 's|^openai_base_url = .*|openai_base_url = "http://127.0.0.1:18765/v1"|' "$cfg"
    else
      printf '%s\n' 'openai_base_url = "http://127.0.0.1:18765/v1"' >>"$cfg"
    fi
    if ! grep -q 'model_provider = "tensoris"' "$cfg"; then
      cat >>"$cfg" <<'EOF'

model_provider = "tensoris"

[model_providers.tensoris]
name = "tensoris"
base_url = "http://127.0.0.1:18765/v1"
wire_api = "responses"
supports_websockets = false
requires_openai_auth = true
EOF
    fi
  fi
fi

exec "$REAL" "$@"
