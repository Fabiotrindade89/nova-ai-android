#!/data/data/com.termux/files/usr/bin/bash
# NOVA Tavily account key setup: writes only one private key file.
set -euo pipefail
APP="${HOME}/NOVA_V1_APP"
DATA="${APP}/data"
if [[ ! -d "$APP" || ! -f "$APP/server.py" || -L "$APP" || -L "$DATA" ]]; then
  echo "HOLD: instalação NOVA não reconhecida"
  exit 1
fi
if [[ ! -d "$DATA" ]]; then
  echo "HOLD: pasta data ausente; não criar noutra localização"
  exit 1
fi
umask 077
FILE="$DATA/tavily.key"
if [[ -L "$FILE" ]]; then
  echo "HOLD: destino de credencial é link simbólico"
  exit 1
fi
echo "Introduz a chave API Tavily do plano GRATUITO (não será mostrada):"
IFS= read -r -s -p "Chave Tavily: " API_KEY
printf '\n'
if [[ "$API_KEY" != tvly-* || ${#API_KEY} -lt 16 || "$API_KEY" == *[[:space:]]* ]]; then
  echo "HOLD: chave Tavily inválida; nada guardado"
  unset API_KEY
  exit 1
fi
TMP="$(mktemp "$DATA/.tavily-key.XXXXXXXX")"
trap 'rm -f "$TMP"' EXIT
printf '%s' "$API_KEY" > "$TMP"
chmod 600 "$TMP"
mv -f "$TMP" "$FILE"
unset API_KEY
trap - EXIT
echo "Chave Tavily configurada em NOVA_V1_APP/data/tavily.key (permissões 600)."
echo "Não publiques este ficheiro, nem atives pay-as-you-go na Tavily."
