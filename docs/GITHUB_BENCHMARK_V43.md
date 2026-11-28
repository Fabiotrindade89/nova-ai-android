# NOVA V4.3 — revisão comparativa de assistentes open source

Data: 11 de novembro de 2026. Âmbito: assistente **pessoal**, construído e
executado no OPPO/Termux. O resultado é implementação original, não um fork
nem integração das aplicações externas. Nenhuma chamada paga, alteração
de dados reais, acesso a NEXUS/FM26 ou nova dependência no Android.

## Referências verificadas no GitHub

| Projeto | Padrão encontrado | Licença observada | Escolha para a NOVA |
|---|---|---|---|
| [Open WebUI](https://github.com/open-webui/open-webui) | Menu de modelos, memória e conhecimento; interface self-hosted | Licença própria Open WebUI | Experiência compacta e controlos claros, sem instalar o servidor |
| [AnythingLLM](https://github.com/Mintplex-Labs/anything-llm) | Organização de documentos, memórias, otimização de contexto e rotas por regra | MIT | Exportação voluntária de chat e seleção explícita; não adicionar agentes automáticos |
| [GPT Researcher](https://github.com/assafelovic/gpt-researcher) | Filtros e agregação de fontes, investigação por etapas | Apache-2.0 | Manter fontes auditáveis fora da resposta por defeito; futuro trabalho em diversidade de evidência |
| [Morphic](https://github.com/miurla/morphic) | Modos Quick/Adaptive, vários fornecedores de pesquisa, respostas fundamentadas | Apache-2.0 | Tavily+DDG existente e pesquisa discreta; não trazer Next.js/PostgreSQL |
| [CodexBar](https://github.com/steipete/CodexBar) | Quotas por fornecedor, janelas de reposição e estados de consulta | MIT | Separar ausência de limite, dados em cache e valores publicados |
| [Free Claude Code](https://github.com/Alishahryar1/free-claude-code) | Classes de falhas, routing, limites, fallback | AGPL-3.0-only | Catálogo consultável e sem retries automáticos ou proxy pesado |

Este projeto **não copia código** de nenhum destes repositórios e não o
submete a outra licença. Referências são conceitos e padrões de produto.

## Implementação nesta fase (P0)

1. **Gestor de modelos mobile compacto.** Os oito modelos são inicialmente
   uma lista de nomes + estado (grátis/pago/em uso). O detalhe técnico,
   preços configurados, aviso e ID só aparecem depois de tocar na linha
   expansível. Reduz o ruído nas capturas reais do OPPO sem apagar
   informação. HTML construído com `textContent`, sem HTML remoto.
2. **Consulta opcional de cada modelo na OpenRouter.** O botão «Consultar
   preço no catálogo OpenRouter» faz exatamente um GET autenticado a
   `/api/v1/model/{autor}/{slug}` para o ID **predefinido no backend**,
   nunca a URL escolhida pelo utilizador. O resultado indica preço
   por milhão de tokens, taxa fixa por pedido e contexto anunciado,
   quando publicados. Cache em memória por ID/credencial durante 5 min;
   nunca faz inferência, pesquisa, ajuste do modelo, tentativa paga
   nem garantia de disponibilidade real. O roteador `openrouter/free`
   é explicitamente dinâmico.
3. **Quotas com semântica correta.** `limit=null` na OpenRouter é
   «sem teto próprio da chave», **não** saldo ilimitado. A conta pode
   ter saldo insuficiente, orçamento efetivo e limites de pedidos.
   `key.limit=null` na Tavily é «sem teto específico desta chave»,
   diferente do limite da conta. Campos ausentes continuam a ser
   «não informado». A interface mantém a data da consulta, avisos
   de cache e nota de possíveis atrasos na atualização.
4. **Corrida de estado no gestor.** Alterar tarefa, prioridade ou
   sensibilidade invalida imediatamente a recomendação anterior,
   e respostas HTTP atrasadas não podem reativar uma recomendação
   com filtros antigos. Se «sensível» estiver ativo, o botão nunca
   aplica `free_*`. A escolha do modelo continua manual.
5. **Exportação voluntária de conversa.** Uma ação explícita com
   confirmação cria um JSON no OPPO com as últimas até 1000 mensagens
   guardadas (máximo de 5 milhões de caracteres), timestamps e indicação
   explícita de truncagem caso exceda o limite de linhas/caracteres.
   Não exporta notas de memória, anexos, chaves, faturação ou texto
   de páginas visitadas. Os textos das mensagens **podem conter
   dados privados**; o utilizador deve proteger o ficheiro Downloads.
   Não utiliza rede externa nem IA.

## Critérios de aceitação

- `NOVA_OFFLINE=1 python3 evaluations/run_tests.py`: sem chamadas
  reais a fornecedores, dados reais, subprocessos de testes nem custos.
- CI separada com `node --check` para o JavaScript embutido.
- Smoke sintético: atualizador, browser opcional e avaliador.
- `tools/upgrade_oppo_release.py` aceita apenas hashes completos
  conhecidos de `server.py` e `index.html`, exige nove módulos
  invariáveis, serviço parado, backup verificável e rollback.
- NO OPPO: modelo recomendado ainda selecionado manualmente; mudar
  «informação sensível» invalida uma sugestão gratuita; consulta
  de preços reflete dados da OpenRouter, não um benchmark; limites
  Tavily e OpenRouter distinguem chave/conta; exportação só após
  confirmação e sem enviar dados para outro serviço.

## Lista de melhorias futuras (não incluídas nesta atualização)

| Prioridade | Proposta | Por que não instalar já |
|---|---|---|
| P1 | Pesquisa com diversidade de domínios e verificação de citações | Requer avaliação contra respostas reais e evita descartar fontes oficiais relevantes |
| P1 | Históricos paginados e exportação por partes para conversas enormes | Exige migração do frontend e experiência de recuperação |
| P1 | Gestão de contexto por relevância e orçamento de tokens | Alto risco de omitir informação útil ou expor memória não relacionada |
| P2 | Pesquisa progressiva sem falsa descrição de etapas | Streaming precisa mudar o contrato HTTP e a contabilidade |
| P2 | Diagnósticos de fornecedor com estados observáveis | Precisa de sondagens sem inferência e autorização de frequência |
| P2 | Agentes, schedulers e ferramentas | Implica novos poderes e custo; não abrir acessos a NEXUS/FM26 |
| Não recomendado | Instalar Open WebUI/AnythingLLM/Morphic/FCC completos | Recursos, requisitos e licenças excessivos para o OPPO pessoal |

A NOVA continua independente dos projetos NEXUS e FM26.
