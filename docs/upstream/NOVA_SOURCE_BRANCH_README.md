# NOVA AI — OPPO / Termux

Aplicação pessoal desenvolvida para Android/Termux. **Este branch é candidato a
baseline canónica**, não uma atualização instalada automaticamente.

## Arquitetura

- Interface móvel monocromática UI V3 servida localmente em
  `127.0.0.1:${NOVA_PORT:-8765}` (a instalação OPPO conhecida usa a porta
  `18767`).
- Servidor Python no Termux, histórico e memória persistente em SQLite local.
  Em cada chamada é usado apenas um subconjunto do histórico, memórias e
  notas; não há treino ou alteração dos pesos do modelo.
- Modelos remotos selecionáveis via OpenRouter. O modelo e o preço podem
  variar. O custo interno é **estimado**, não substitui o limite da chave
  definido no fornecedor.
- Pesquisa DuckDuckGo e leitura limitada de páginas HTTPS; fontes e excertos
  não equivalem a factos verificados. Perguntas sobre as capacidades da
  própria NOVA não devem desencadear pesquisa genérica automática.
- Documentos locais importados **explicitamente** (TXT e PDF digitais quando
  suportados): apenas excertos escolhidos são enviados para análise remota.
- Laboratório de código: propostas e auditoria estática; criação de
  ficheiros apenas no diretório próprio e após aprovação humana. **Não executa
  automaticamente código criado**.

## Isolamento e privacidade

A NOVA é independente de **NEXUS, FM26 e outros projetos pessoais**:
não percorre as suas pastas, não os lê automaticamente, não tem
integrações nem permissões especiais para os modificar.

Não colocar credenciais em código, capturas, prompts ou repositórios.
`data/`, chaves, logs, backups e bases de dados estão excluídos de Git.
O conteúdo enviado a modelos remotos é processado por fornecedores externos;
consultar as respetivas políticas antes de incluir dados privados.

## Referência de desenvolvimento

- `docs/OPPO_CANONICAL_BASELINE.md`: versão instalada identificada,
  cadeia de PRs, auditoria de hashes offline e gates de lançamento.
- `docs/SELF_CAPABILITY_SEARCH_REGRESSION.md`: regressão de pesquisa e
  correção conservadora.
- `docs/UI_STABLE_REVIEW.md`: design UI V3, testes e mecanismo de backup.
- `docs/RELEASE_READINESS.md`: evidência e limites da RC anterior;
  não certifica este branch.
- `evaluations/run_tests.py`: regressão offline usando fixtures sintéticas.
- `tools/oppo_baseline_report.py`: relatório **só de código**, sem leitura
  de conteúdos de `data/`, para comparar fonte e OPPO.

## Desenvolvimento e instalação

Este branch foi reconstruído do runtime do PR #4, acrescentando a UI V3
sem substituir o JavaScript de uploads, e a correção da pesquisa autorreferente.
A imagem e usabilidade V3 foram aprovadas pelo proprietário no OPPO, mas a
equivalência de toda a pasta instalada com este commit ainda não foi demonstrada.

**Não aplicar o instalador completo na instalação operacional** sem verificar
a compatibilidade com `tools/oppo_baseline_report.py`, criar backup SQLite
consistente e testar rollback. Nunca realizar `git pull` seguido de
substituição indiscriminada de `server.py` ou `data/`.

Para testes de desenvolvimento:

```bash
export NOVA_OFFLINE=1
python3 evaluations/run_tests.py
```

Não adicionar funcionalidades por rotina. Codex deverá corrigir falhas
observadas e submeter propostas em PRs pequenos, com regressões, revisão
humana e testes no OPPO antes de atualização operacional.

## NOVA V4 — pesquisa, modelos gratuitos e respostas limpas

- Motor primário opcional Tavily Search API `basic`; 1.000 créditos mensais
  do plano gratuito (sem cartão), credencial definida localmente no OPPO.
  Quando não está configurado ou não devolve fontes, o backend usa o
  DuckDuckGo como alternativa, sem contornar bloqueios HTTP.
- `tools/configure_tavily.sh` recolhe a chave silenciosamente e guarda-a em
  `NOVA_V1_APP/data/tavily.key`, com permissões 600. É necessário criar
  conta no portal Tavily e manter `pay-as-you-go` **desativado**.
- Opções de modelos gratuitos **facultativas** na OpenRouter. Os modelos
  gratuitos têm limites e podem registar pedidos: não lhes enviar dados
  privados ou documentos sensíveis.
- UI: botão para a última mensagem; indicador de processamento enquanto
  aguarda o pedido; resposta limpa, com fontes e verificações numa área
  recolhida. Citações essenciais podem continuar visíveis.
- Ver detalhes, limites, privacidade e testes em
  `docs/SEARCH_UI_V4.md`.

A NOVA não faz streaming de tokens nem apresenta etapas internas artificiais.
Fontes e resultados pesquisados não constituem verificação independente.

## Limites e consumo (consulta manual)

No menu lateral, tocar em **Limites e consumo**. A NOVA consulta apenas
`GET /api/usage/limits` quando o utilizador abre ou atualiza o painel.
O servidor consulta `GET https://api.tavily.com/usage` e
`GET https://openrouter.ai/api/v1/key` com as credenciais já instaladas.

Apresenta créditos da conta/chave Tavily, limites financeiros da chave
OpenRouter, pedidos gratuitos diários quando disponibilizados e a
estimativa interna da NOVA em secções distintas. **Não invoca modelos nem
pesquisas, não revela credenciais no navegador e não atualiza em background**.
Qualquer dado não reportado aparece como «Não disponível», sem inferência.
Informações e testes: `docs/USAGE_LIMITS_MENU.md`.

## NOVA V4.3 — melhorias de interface, preços e exportação

A NOVA inclui agora:
- Gestor de modelos compacto no Android, com detalhe expansível e
  recomendação manual protegida contra mudanças tardias de critérios;
- Consulta individual **a pedido** do catálogo da OpenRouter
  (`GET /api/models/live?key=...`), com cache de 5 minutos. Informa
  preços publicados e contexto anunciado, não garante disponibilidade
  nem consome tokens de inferência;
- Limites de chave OpenRouter/Tavily corretamente distinguidos do teto
  da conta: um valor `null` não significa créditos infinitos;
- **Exportar conversa** no menu, após confirmação, guarda um JSON na
  pasta Downloads. Exporta até 1000 mensagens, sem memórias, anexos,
  faturação ou chaves; pode conter conteúdo pessoal da conversa.

Implementação e melhorias propostas inspiradas em projetos open source:
`docs/GITHUB_BENCHMARK_V43.md`. Nenhum componente externo foi copiado
ou instalado, nem se concedeu acesso a NEXUS/FM26.

O deploy no OPPO usa apenas o atualizador de dois ficheiros
`tools/upgrade_oppo_release.py`, com hashes, backup e rollback.
