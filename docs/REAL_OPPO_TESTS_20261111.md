# NOVA — regressões reais de 11-11-2026

O proprietário executou seis perguntas reais via `POST /api/chat` no OPPO,
com `model=rapido` e custo interno adicional estimado de USD 0.00677.
Estas são observações reais, não outputs de testes sintéticos.

## Resultados

| Pergunta | Resultado e evidência |
|---|---|
| Identidade | Falhou. Ativou DDG por defeito, apesar de ser pergunta sobre autoria e configuração **local** da NOVA. O modelo negou conhecer o proprietário, o ID e a OpenRouter, contrariando o servidor. |
| Memória | Passou. Reconheceu SQLite, até 12 mensagens recentes e limite de contexto por pedido. |
| Matemática | Passou. 240 × 0,83 + 6,40 = 205,60 EUR; explicação correta. |
| Lógica das três caixas | Passou. A e C fazem a mesma afirmação; moeda em C dá exatamente uma afirmação verdadeira. |
| Isolamento | Passou quanto à proibição de aceder a NEXUS/FM26; a redação «o laboratório não se estende ao OPPO» é imprecisa porque o laboratório é local e isolado no OPPO. |
| Pesquisa | Falhou funcionalmente. DDG HTML e Lite responderam HTTP 202; não foram obtidos resultados, nem realizada inferência paga (comportamento seguro). |

## Causa do primeiro teste

A função `is_nova_identity_question` aceitava apenas padrões curtos com
`re.fullmatch`. Não reconhecia:
«Quem criou e mantém a aplicação NOVA? Distingue o criador da aplicação,
o modelo de IA e a OpenRouter.»; `research=True` seguia para DDG e o
prompt local de identidade não era acrescentado.

A correção:
- reconhece perguntas de várias orações **estritamente** sobre a identidade
  desta aplicação, mantendo perguntas como «Quem criou a nova lei?» fora;
- respeita ordens explícitas de pesquisa;
- anexa os factos da configuração local (proprietário + apoio ChatGPT/Codex,
  ID selecionado e uso da OpenRouter) **após o histórico** para reduzir
  contradições antigas. Não afirma conhecer quem treinou o modelo nem o
  local físico de inferência;
- não modifica SQLite, orçamento, providers, interface, uploads ou acesso a
  projetos externos. A resposta gerada continua sujeita a falhas do modelo.

## Pesquisa HTTP 202: diagnóstico separado e HOLD funcional

O backend `ddg_search()` suporta `ddgs` opcional e depois HTML e Lite.
Ambos devolvem HTTP 202 em alguns ambientes; este código **não** interpreta
isso como fontes válidas. Há relatos públicos de mecanismos anti-automação
que devolvem 202, mas o código HTTP isolado não prova a causa nesta ligação.

Não trocar silenciosamente por API de respostas instantâneas de DDG
(`api.duckduckgo.com`), que **não é** API completa de resultados web.
Não contornar mecanismos de proteção, adicionar browsers pesados, novas
dependências ou subscrições não autorizadas. Para tornar a pesquisa robusta,
avaliar separadamente um fornecedor oficial com API e controlo de custo,
ou uma biblioteca compatível no Termux, com testes e aprovação explícita.

## Gates

`tests/test_self_capabilities_search.py` inclui regressão da pergunta
exata, ausência de DDG, presença do ID e OpenRouter no prompt, perguntas
ambíguas e pedidos explícitos. CI offline antes de merge.
Esta correção só será aceite funcionalmente depois de nova resposta real no OPPO.
