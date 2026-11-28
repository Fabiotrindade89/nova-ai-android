# NOVA OPPO — limites e consumo no menu

Status: candidata, ainda não instalada no OPPO.

## Valores disponíveis sem gastar tokens

O utilizador abre o menu lateral e escolhe **Limites e consumo**.
O pedido é feito **uma vez ao abrir** e apenas quando tocar em
**Atualizar limites** posteriormente. A página não consulta os fornecedores
a cada mensagem nem faz polling. Para evitar chamadas repetidas aos
endpoints de quotas, o servidor guarda a última consulta por combinação
de credenciais durante **90 segundos**. Neste intervalo, o painel apresenta
explicitamente «em cache», com a **data e hora da consulta original**.
Mudança de chave invalida o cache. Isto não bloqueia o chat nem faz uma
verificação silenciosa quando o utilizador escreve mensagens.

- **Tavily:** `GET https://api.tavily.com/usage` com a chave Tavily local.
  Mostra `account.current_plan`, `account.plan_usage` e
  `account.plan_limit`, com créditos restantes calculados localmente.
  Apresenta à parte `key.usage` e `key.limit`; `null` significa
  que não há limite *específico da chave* comunicado, nunca que a conta
  tem créditos ilimitados. Qualquer `paygo_usage > 0` recebe aviso, sem
  assumir valor em USD. Este endpoint foi confirmado por implementações
  de terceiros e documentação da integração Tavily; se uma conta não o
  disponibilizar, indicar indisponível, sem estimar números oficiais.

- **OpenRouter:** `GET https://openrouter.ai/api/v1/key` com a
  chave do próprio servidor. Apresenta `usage_monthly`, `limit`,
  `limit_remaining` (USD, quando presentes) e o contador
  `free_model_daily_requests.{used,limit,remaining}`, se fornecido.
  Este contador corresponde à quota diária agregada dos modelos gratuitos
  sujeitos a limite da conta e não ao saldo de cada modelo. O campo antigo
  `rate_limit` é depreciado e é ignorado. Não inferimos limites
  individuais a partir do contador agregado.

- **NOVA:** a estimativa local de `spend()` em USD e a barreira
  interna configurada. Claramente distinta dos limites verificados.

**Fontes:** documentação oficial da OpenRouter
https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key
e https://openrouter.ai/docs/api-reference/limits;
a integração Tavily documentada em
https://github.com/steipete/CodexBar/blob/main/docs/tavily.md
e na documentação da ferramenta Tavily em
https://www.tavily.com/pricing.

## Segurança e custos

Ambos os endpoints são apenas GET de consulta; não efetuam inferência,
nem fazem pesquisas. A resposta da NOVA é um JSON reduzido e explicitamente
selecionado, que **não inclui** chaves, cabeçalhos, identificadores de conta,
respostas brutas, hashes ou logs dos fornecedores.

Sem chaves, apresenta «não configurado». Em modo `NOVA_OFFLINE=1`, não
lê chaves nem liga à rede. HTTP 401/429, timeout e JSON inválido produzem
estado «indisponível», não números falsos. Ninguém deve partilhar capturas
do menu que incluam dados financeiros sem rever a privacidade.

A consulta não garante atualizações em tempo real perfeitas: os saldos
representam o instante de atualização e podem diferir dos dashboards.
O limite interno é apenas um mecanismo de segurança secundário: os
**plafonds pagos e o pay-as-you-go devem ser controlados no fornecedor**.

## Limitações honestas

- A OpenRouter não expõe consumo individual por modelo através deste
  endpoint. Não inventar “12 pedidos restantes para Gemma”, por exemplo.
- A quota por minuto dos modelos `:free` e limites do fornecedor
  podem diferir da quota diária partilhada. Consultar a documentação
  OpenRouter, não inferir valores a partir do saldo.
- A Tavily pode configurar limites diferentes por chave e conta; nunca
  subtrair um do outro como se fossem o mesmo saldo.
- Nenhuma credencial é enviada para o navegador: os pedidos HTTP aos
  fornecedores são feitos pelo servidor local Termux.
- O isolamento NEXUS/FM26 e os ficheiros `data/` não mudam.

## Validação e atualização

- Testes em `tests/test_usage_limits_ui.py` com dados sintéticos:
  contadores oficiais, `null`, HTTP 429, limpeza de erros, modo offline
  e ausência de chamadas pagas.
- `evaluations/browser_smoke.cjs`: abertura manual do painel, verificação
  de valores, atualização explícita e inexistência de polling inicial.
- A função `usage_limits()` usa cache de 90 segundos e preserva o instante
  real de verificação. Os testes cobrem a reutilização e a invalidação
  quando as credenciais mudam.
- Atualização operacional: `tools/upgrade_oppo_release.py` com SHA-256 de
  fonte/destino, backup e rollback. Apenas `server.py` e `index.html`.
- O resultado real para esta conta exige teste no OPPO com as duas chaves
  existentes. **CI sintética não é prova de saldo real**.
