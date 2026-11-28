#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if ! command -v pkg >/dev/null 2>&1; then
  echo 'Este instalador é apenas para Termux. Não é necessário PC.' >&2; exit 1
fi
printf '\nA instalar NOVA AI v0.3 em %s\n' "$ROOT"
echo 'O instalador não mexe no NEXUS, FM26 ou WhatsApp.'
pkg update -y
pkg install -y python curl
mkdir -p "$ROOT/data" "$ROOT/logs"
chmod 700 "$ROOT/data"
if python3 -m pip --version >/dev/null 2>&1; then
  echo 'A instalar biblioteca opcional de pesquisa DuckDuckGo...'
  python3 -m pip install --disable-pip-version-check ddgs || echo 'Aviso: ddgs não instalou. Pesquisa via HTML continua disponível.'
else
  echo 'Aviso: pip indisponível. Pesquisa via HTML continua disponível.'
fi
python3 -m py_compile "$ROOT/server.py"
chmod +x "$ROOT"/*.sh
printf '\nInstalação básica concluída.\n1) Cria chave em https://openrouter.ai/keys com limite de 10 USD e auto-top-up desligado.\n2) bash configurar_chave.sh\n3) bash iniciar.sh\n4) Abrir http://127.0.0.1:8765\n'
