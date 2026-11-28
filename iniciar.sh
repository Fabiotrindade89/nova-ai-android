#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${NOVA_PORT:-8765}"
if [[ ! "$PORT" =~ ^[0-9]+$ ]] || (( 10#$PORT < 1024 || 10#$PORT > 65535 )); then
  echo 'NOVA_PORT deve ser um inteiro entre 1024 e 65535.' >&2; exit 1
fi
export NOVA_PORT="$PORT"
mkdir -p "$ROOT/logs"
if curl -fsS --max-time 2 "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; then
  echo 'A porta selecionada já tem um servidor. Confirma se é uma versão anterior da NOVA e pára-a com o respetivo parar.sh antes de iniciar a v0.3.' >&2; exit 1
fi
if (echo > /dev/tcp/127.0.0.1/"$PORT") >/dev/null 2>&1; then
  echo 'Porta selecionada já ocupada por outro processo; não vou interferir.' >&2; exit 1
fi
cd "$ROOT"
nohup python3 "$ROOT/server.py" > "$ROOT/logs/nova.log" 2>&1 < /dev/null &
PID=$!
printf '%s\n' "$PID" > "$ROOT/logs/nova.pid"
sleep 1
if ! kill -0 "$PID" 2>/dev/null; then
  echo 'Erro ao iniciar: vê logs/nova.log';exit 1
fi
printf 'NOVA iniciada em http://127.0.0.1:%s\nPara desligar: bash parar.sh\n' "$PORT"
