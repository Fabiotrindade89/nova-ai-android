# NOVA V4.4 — qualidade de pesquisa e recuperação de contexto

Âmbito: implementação incremental, compatível com a V4.3 funcional
no OPPO. O utilizador priorizou conclusão e validação, sem custos novos,
sem alterações à SQLite operacional, credenciais, uploads ou NEXUS/FM26.

## Melhorias implementadas

1. **Seleção conservadora de evidências:** antes de ler URLs, a NOVA
   classifica localmente os resultados recebidos por relevância textual
   e prioriza domínios distintos. A indicação de possível fonte
   primária depende apenas de padrões de URL já existentes em
   `nova_investigate.official_candidate`; **nunca é prova da verdade**.
   Nenhum resultado é eliminado por este passo; os links duplicados
   do mesmo domínio podem permanecer com o estado correto de
   «apenas excerto».
2. **Custo controlado:** continuam, no máximo, as mesmas **duas
   consultas** por pesquisa aprofundada e quatro páginas extraídas
   pela biblioteca existente. Não há consulta adicional à Tavily,
   DuckDuckGo, OpenRouter ou a um segundo modelo para validar respostas.
   Nenhuma segunda tentativa paga automática.
3. **Proveniência correta:** o texto enviado ao modelo passa a
   distinguir `EXCERTO DO MOTOR DE PESQUISA` em vez de rotular
   todos os resultados como DuckDuckGo, mesmo quando vieram da Tavily.
   Leitura total, parcial ou não efetuada mantém indicação separada.
4. **Cobertura de evidência observável:** o resultado de chat inclui
   `source_evidence` com número de domínios distintos, páginas lidas,
   páginas parciais, links indisponíveis e candidatos a fontes
   primárias. `claims_verified_independently=false` é explícito:
   este contador **não verifica a verdade de uma afirmação**.
5. **Melhor recuperação de contexto guardado:** para uma pergunta sem
   pesquisa atual, as notas previamente guardadas são classificadas
   pela coincidência com título/assunto/excerto realmente extraído.
   Evitam-se URLs repetidas no contexto enviado ao modelo. Não são
   criadas novas memórias, nem se lêem notas privadas não selecionadas.

## Limites e próximos gates

- Reordenar fontes muda quais páginas cabem no orçamento de leitura
  de quatro artigos. É por isso que se testa a diversidade, uma
  fonte possivelmente primária e a preservação de todas as URLs.
- A NOVA continua incapaz de confirmar verdade só por extrair
  texto. A crítica de fontes é apresentada ao modelo e ao utilizador
  conforme as evidências, sem novas chamadas automáticas.
- Sem novos modelos, novas dependências, migração de banco de dados
  ou mudança visual.
- Testes `tests/test_v44_source_evidence.py` com motores, artigos,
  histórico e respostas de modelo **simulados**.
- A CI executa a suite offline, `node --check`, a instalação sintética
  com hashes e o avaliador. O OPPO deve aceitar a release apenas após
  a verificação dos hashes da V4.3 e criação de backup.

## Referências arquiteturais

A abordagem inspira-se em seleção e diversidade de evidências no
GPT Researcher (Apache-2.0), modos de pesquisa do Morphic
(Apache-2.0) e recuperação de contexto no AnythingLLM (MIT).
Nenhum código desses repositórios foi copiado.

- https://github.com/assafelovic/gpt-researcher
- https://github.com/miurla/morphic
- https://github.com/Mintplex-Labs/anything-llm
