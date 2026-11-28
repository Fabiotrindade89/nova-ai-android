# NOVA OPPO — pesquisa gratuita, modelos e UX V4

Revisão de 11 de novembro de 2026. Candidata de desenvolvimento: **não é
prova de instalação no OPPO**. Objetivos: resolver a pesquisa que devolvia
HTTP 202; acrescentar 3 alternativas gratuitas; respostas mais limpas;
fontes/verificações a pedido; indicador de processamento; salto para a
mensagem mais recente sem perder a leitura de mensagens antigas.

## Decisão de arquitetura

**Pesquisa principal: Tavily Search API, plano Researcher gratuito.**
Documentação: https://docs.tavily.com/documentation/api-reference/endpoint/search
Preços: https://www.tavily.com/pricing

- 1.000 créditos/mês, sem cartão (dados publicados em 2026). **A conta e a
  chave da Tavily têm de ser criadas pelo proprietário**; não estão incluídas
  no Git nem na aplicação. Não ativar `pay-as-you-go` nem criar subscrição
  paga. A disponibilidade e os termos podem mudar.
- Sem chave válida, mantém-se a pesquisa DuckDuckGo existente; não se
  inventam fontes. O DDG pode continuar a devolver HTTP 202.
- Com chave, `web_search` experimenta uma Tavily `search_depth=basic`
  (um crédito por chamada) via HTTPS/JSON; em caso de erro ou zero fontes
  faz fallback para a pesquisa pública DDG. **Não existe fallback automático
  para outra API paga**, nem bypass anti-bot nem tentativas repetidas de
  pesquisa fora dos limites definidos. O modo aprofundado faz no máximo
  duas pesquisas e tenta ler até quatro páginas. A aprendizagem periódica
  também pode consumir créditos Tavily; a conta gratuita impõe o plafond
  real. A NOVA não mede o saldo de créditos da Tavily.
- Pedimos apenas títulos, URLs e excertos, nunca respostas prontas, imagens
  ou conteúdo bruto da API. A leitura HTTPS de páginas continua a ser uma
  operação separada, limitada e sem garantia de acesso. URLs locais,
  não-HTTPS e endereços IP privados não entram nos resultados Tavily.
- O fornecedor vê as consultas de pesquisa. **Não escrever dados sensíveis
  em perguntas que ativam a pesquisa**, nem transmitir credenciais.

### Ativar a Tavily no OPPO (sem colar a chave nesta conversa)

1. Criar uma conta em https://app.tavily.com/ no plano gratuito. Obter a
   chave pessoal. Confirmar que `pay-as-you-go` está desativado.
2. Depois de instalar a release, no Termux:
   `bash "$HOME/nova_release_source/tools/configure_tavily.sh"`.
   A chave é lida sem eco e escrita com `chmod 600` em
   `~/NOVA_V1_APP/data/tavily.key`, sem publicação nem logging.
3. A NOVA lê a chave ao receber pedidos (não exige reinício do Python).
   Um teste `GET /api/search/test` usa pesquisa real e pode consumir um
   crédito; nenhum autoteste offline utiliza rede.
4. Se a pesquisa falhar, recolher apenas `engine`, `error`, `results`
   sem chaves, cabeçalhos de autorização ou conteúdos de `data/`.

## Modelos gratuitos opcionais via OpenRouter

IDs atuais verificados nas páginas oficiais:

- `openrouter/free` — roteador automático de modelos gratuitos;
- `nvidia/nemotron-3-ultra-550b-a55b:free` — forte em tarefas complexas e
  código, mas o endpoint gratuito pode registar prompts para melhorar serviços;
  **não enviar dados privados/confidenciais**;
- `google/gemma-4-26b-a4b-it:free` — compacto e generalista.

Os três têm `input=0`, `output=0` e `reserve=0` como preço **nominal**
no catálogo de 11/11/2026; não se substitui automaticamente um modelo por
outro. Modelos gratuitos podem ficar indisponíveis ou sujeitos a limites
(20 req/min e 50 req/dia para endpoints `:free`, em conta sem 10 USD de
créditos comprados); restrições, retenção e privacidade variam por provedor.
Se a OpenRouter deixar de oferecer um ID gratuitamente, a chamada deve
falhar sem troca silenciosa para um equivalente pago. Não existe garantia
de custo zero fora do que o fornecedor efetivamente cobrar; gastos devem
ser confirmados no painel OpenRouter.

IDs e tarifas: https://openrouter.ai/collections/free-models/
e páginas específicas dos modelos em https://openrouter.ai/ .

## Interface em duas camadas

- A resposta aparece sem cabeçalhos ou rodapés de investigação por defeito.
  O modelo recebe uma instrução explícita para responder diretamente e só
  citar fontes quando forem necessárias ou solicitadas. **Isso é uma regra
  de apresentação, não garantia de obediência do LLM**.
- Os dados `sources` e `quality` continuam na resposta JSON e em
  `chat_sources`/SQLite; são mostrados num `<details>` fechado por
  defeito, **Fontes e verificações**, consultável em qualquer altura.
  Exceção: o texto do modelo pode incluir uma citação essencial para
  sustentar uma afirmação; nunca remover evidências críticas por força.
- O botão **Copiar resposta** copia só a resposta. O painel oferece
  **Copiar com fontes**, sob escolha explícita.
- Em processamento aparece um marcador simples «A preparar a resposta…».
  O servidor ainda não faz streaming nem emite passos de pesquisa; não
  inventar a fase atual nem afirmar que houve pesquisa antes de a confirmar.
  Ao terminar, o indicador desaparece.
- O botão **Última mensagem** aparece quando o utilizador está afastado do
  fim da conversa, sobre a zona do chat, e navega para baixo. Novas mensagens
  não devem interromper quem lê mensagens mais antigas. O envio de uma nova
  pergunta conduz deliberadamente ao fundo.
- O tema preto/cinzento/branco UI V3 e os botões existentes permanecem.
  O aviso de privacidade dos modelos gratuitos aparece no painel de ferramentas
  ao selecionar esses modelos.

## Gate de lançamento

1. CI `NOVA_OFFLINE=1 python3 evaluations/run_tests.py`: rede externa
   bloqueada, sem chaves reais, sem cobranças.
2. Browser smoke (quando Chromium disponível): 360/412 px, salto para
   o fundo, painel de fontes fechado, estado de processamento, seleção
   de modelos grátis, upload e histórico intactos.
3. Atualizador de código com SHA-256 verificados, backup e rollback;
   não usar o instalador completo sobre SQLite operacional.
4. Teste real controlado no OPPO com uma pesquisa; se não houver chave
   Tavily, declarar claramente o bloqueio da pesquisa e não pagar chamada
   a um modelo para inventar fontes.
5. Verificar no OPPO teclado Android, contraste, fontes, scroll, documentos,
   estado do chat, modelo escolhido e contagem/limites de gastos no provedor.

**Nunca adicionar acessos a NEXUS, FM26 ou outros projetos.**
