# NOVA V4.2 — gestor de modelos com escolha explícita (OPPO)

## Decisão

A NOVA mantém o encaminhamento atual para OpenRouter e todas as chaves
privadas fora do HTML. Não instala o proxy Free Claude Code, não copia código
AGPL e não acrescenta dependências ao Termux. Esta funcionalidade foi
implementada de forma independente após estudar o padrão de separação entre
modelos, fornecedores, erros e quotas do Free Claude Code.

## Como funciona

No menu, abrir **Gestor de modelos**. Selecionar:
- Tarefa: conversa, pesquisa, análise ou programação
- Prioridade: equilíbrio, economia, gratuito ou análise/complexidade
- Informação privada ou sensível: sim/não

Tocar em **Recomendar modelo**. A NOVA chama **apenas o próprio servidor
local**, na rota `GET /api/models/advice`. O algoritmo é determinístico,
sem pesquisa e **zero chamadas pagas**. Mostra o modelo recomendado,
alternativas, razão e avisos de privacidade; apresenta todos os 8 modelos
já configurados. As tarifas mostradas são o **preçário estático da
configuração local**, não dados confirmados da OpenRouter em tempo real.
A disponibilidade dos modelos não é consultada nem garantida.

**O modelo selecionado no chat não muda com a recomendação.**
O utilizador tem de tocar em **Selecionar para a próxima pergunta**.
Não existem fallbacks automáticos, retries, envio silencioso de perguntas,
acesso a pastas, execução de código ou leitura de memória.

Um pedido marcado como sensível nunca recomenda modelos `free_*`.
Em particular, preferir gratuito com dados privados sugere
`economico`, com aviso explícito de que a política de privacidade dos
provedores deve ser consultada (o modelo pago também é remoto).

### Categorias de erros

A resposta técnica a uma falha HTTP da OpenRouter passa a incluir
`reason_code`, `automatic_retry=false` e uma mensagem curta:
- 401 — autenticação;
- 402 — orçamento ou cobrança;
- 403 — permissões;
- 404 — modelo inexistente/indisponível;
- 413 — contexto grande;
- 429 — quota de pedidos;
- 5xx — falha a montante, com resultado potencialmente incerto.

Não se interpreta qualquer falha como autorização para repetir uma chamada.
Não se devolvem headers, chaves de API, tokens nem resposta bruta dos
fornecedores.

## Integração com V4.1

O painel **Limites e consumo** permanece. As quotas reais só aparecem quando
reportadas por Tavily/OpenRouter; o gestor de modelos não inventa quantas
perguntas faltam para cada modelo. Os modelos gratuitos podem estar
indisponíveis ou sujeitos a políticas de dados próprias.

O motor de pesquisa Tavily, a opção DDG, a memória SQLite, anexos,
tratamento de entrega desconhecida no chat e o isolamento NEXUS/FM26
permanecem inalterados.

## Validação exigida

- `NOVA_OFFLINE=1 python3 evaluations/run_tests.py`
- `tests/test_model_advisor_v42.py` verifica recomendações determinísticas,
  privacidade, ausência de chamadas pagas, classificações e contratos UI.
- `evaluations/browser_smoke.cjs` testa, com respostas sintéticas,
  que a recomendação não altera a seleção até aprovação no botão.
- `tools/upgrade_oppo_release.py` usa hashes da V4.2,
  compara os nove módulos imutáveis, faz backup e permite rollback;
  **apenas server.py e index.html** podem ser substituídos.
- Para confirmar o funcionamento real no OPPO: consultar o menu,
  testar recomendação gratuita/privada, limites Tavily e a
  pesquisa já validada anteriormente; não fazer chamadas pagas
  desnecessárias. CI sintética não é prova de funcionamento no aparelho.

## Referência conceptual

https://github.com/Alishahryar1/free-claude-code
(`application/routing.py`, `core/failures.py`, `core/rate_limit.py`).
Licença AGPL-3.0-only; nenhuma parte da implementação foi copiada.
