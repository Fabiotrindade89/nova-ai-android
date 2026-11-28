#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
umask 077
mkdir -p "$ROOT/data"
echo 'Cria a chave em https://openrouter.ai/keys'
echo 'Define um limite de 10 USD na chave e mantém o carregamento automático desligado.'
read -r -s -p 'Cola aqui a chave OpenRouter (não aparece no ecrã): ' TOKEN
printf '\n'
if [[ "$TOKEN" != sk-or-* ]] || (( ${#TOKEN} < 20 )); then
  echo 'Chave com formato inesperado. Nada foi guardado.' >&2; exit 1
fi
printf '%s' "$TOKEN" > "$ROOT/data/openrouter.key"
chmod 600 "$ROOT/data/openrouter.key"
unset TOKEN
echo 'Chave guardada localmente com permissões restritas. Não a partilhes no chat.'
