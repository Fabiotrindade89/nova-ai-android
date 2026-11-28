# NOVA AI — inventário de máquinas de estados (Issue #3)

> **Nota de atualização (2026-11-10):** este é o inventário original de 43 fluxos
> do snapshot `aff916e`, copiado integralmente para manter rastreabilidade na
> candidata OPPO atual. As linhas abaixo referem-se ao snapshot histórico;
> a reconciliação das mudanças até PR #9 e a intervenção atual estão em
> [STATE_MACHINE_DELTA_OPPO.md](STATE_MACHINE_DELTA_OPPO.md). Não presumir
> que 43 é contagem formal/exaustiva de todos os estados possíveis no Android.
>
## Resultado e fronteira desta auditoria

Recomendação: após fechar a segurança do PR #2, tornar observável **apenas o ciclo
upload → importação**, com estados derivados dos dados já existentes e próximas
ações conservadoras. Não uniformizar todos os fluxos nem criar uma framework de
state machines. A comparação e os critérios estão na [ADR](ADR-UX-DX-AX-STATE.md).

**Auditado:** snapshot `aff916e893a5346cc07d7538afbfa4d80aaa234d`, exclusivamente
`Fabiotrindade89/nova-ai-oppo-private`, em 2026-11-10. Referência original:
`546c3a55d0165da4467b499c1f7dbfc650f8d329`. Branch desta documentação:
`audit/nova-state-machines-issue-3`, separada de `feat/nova-v1-final-release`.
Os números de linha referem-se ao snapshot, não a uma futura revisão do PR #2.

**Implementado nesta missão:** apenas estes documentos. Nenhuma alteração de
runtime, UI, schema, IDs, rotas, permissões ou limites. **Testado Linux/CI nesta
missão:** somente verificações estáticas dos documentos e referências, sem importar
`server` nem executar suites. **Validado no OPPO:** não.

Gate: o PR #2 permanece draft e tem tópicos de isolamento SQLite por encerrar
(`discussion_r4524416973`, `discussion_r4524482130`). No snapshot, as fixtures de
[pesquisa](../tests/test_research.py#L11) e
[fallback](../tests/test_network_fallback.py#L11) já redirecionam DATA, DB_PATH e
KEY_FILE; isso não equivale a revisão de segurança concluída. O
[runner](../evaluations/run_tests.py#L25) ainda depende das fixtures para SQLite.
Não se executou o smoke para demonstrar segurança por acidente. A fase C fica
**bloqueada**, incluindo a escolha de uma base estável e a abertura do PR de
implementação; a leitura estática A/B é preparatória e não contorna esse gate.

## Método e leitura da matriz

Foram inspecionados os pontos de mutação/decisão nos ficheiros permitidos:
`server.py`, `index.html`, os nove `nova_*.py`, `evaluations/` (incluindo workers,
smoke, fixture de browser, dataset e checks), `termux_installer.py`, os seis scripts
raiz e `tests/`. Não se leu `data/`, credenciais, SQLite, memória privada nem
qualquer projeto externo. Nenhum pacote, processo de app ou cron foi iniciado.

A matriz agrupa **43 máquinas/submáquinas**, em vez de enumerar cada combinação
cartesiana de flags. Uma classificação (`provider_filter`, por exemplo) é um
resultado terminal de uma tentativa, não uma transição de uma categoria para
outra na mesma tentativa. Estados *inferidos* são descrições do controlo de fluxo,
não novos valores persistidos. O inventário cobre os fluxos observáveis do código
inspecionado; não é prova formal de ausência de comportamentos adicionais de
Android, rede, browsers, SQLite ou dependências opcionais.

Legenda:

- **C:** comportamento demonstrável por leitura do código/ramo citado, sem nova
  execução. Pode ser uma limitação intencional, não necessariamente um bug.
- **H:** risco/hipótese que exige reprodução sintética; não declarar incidente.
- **R:** achado previamente reproduzido na revisão do PR #2; não repetido aqui.
- **T01–T15:** testes existentes identificados estaticamente, na tabela de cobertura.
  A presença do teste não significa que foi executado nesta auditoria.
- “Sem timeout/cancel” significa sem mecanismo próprio naquele nível; os níveis
  inferiores podem ter timeouts. “Repetição” não autoriza retry automático.

## Matriz de transições — backend e persistência

| ID / fluxo e evidência | Estados e eventos | Guards e transições inválidas | Efeitos / persistência | Repetição e idempotência | Timeout, cancelamento e recuperação | Observabilidade / testes / lacuna |
|---|---|---|---|---|---|---|
| S01 Serviço/Android — [main](../server.py#L976), [iniciar](../iniciar.sh#L4), [parar](../parar.sh#L5) | parado → verificação porta → PID lançado → vivo; falha de arranque; paragem solicitada; suspensão/morte Android | porta selecionada livre, intervalo 1024–65535; parar só PID cujo cmdline corresponde ao server deste ROOT | diretório logs, PID e log; daemon de investigação em memória; socket loopback | iniciar de novo recusa porta ocupada; parar remove PID, não espera confirmação | sondas curl 2 s, espera arranque 1 s; sem supervisor nem restart automático | `/api/health` prova HTTP, não saúde do worker/inferência. T01/T13; H: PID obsoleto/kill Android e corrida entre sonda/bind não ensaiados |
| S02 SQLite/conexão — [db](../server.py#L73) | ausente/antiga → abrir → WAL/schema/migração → commit; contexto → commit/rollback → close | timeout SQLite 15 s; só acrescenta colunas knowledge em falta; schema estrangeiro não é validado pelo runtime | CREATE/ALTER/index e commits em `db()`, mesmo para leituras como spend/health | DDL repetível, mas acesso não é read-only; execução de teste pode tocar uma instalação | falha propaga; processo abrupto depende de WAL; sem recuperação manual automática | C: “offline” não isola DB. R: testes contaminavam a DB real no PR #2. T02/T15; gate obrigatório antes de suites |
| S03 Configuração/inferência — [key/post_remote](../server.py#L141), [configurar](../configurar_chave.sh#L4) | offline / sem chave / chave disponível; envio autorizado pela operação → resultado ou exceção | `NOVA_OFFLINE=1` retorna antes de ler chave; env precede ficheiro; script exige formato e input humano | script escreve chave 0600; runtime não revela valor na API; disponibilidade não verifica crédito/modelo | configurar sobrescreve; retry de inferência não é automático | urlopen 150 s; ausência/offline falham antes da rede | `configured` booleano não distingue offline de sem chave. T03; sem consulta real de chave nesta auditoria |
| S04 Entrada HTTP — [trusted_request/GET](../server.py#L800), [POST](../server.py#L858) | recebido → origem/tipo/tamanho/JSON válidos → handler → HTTP terminal | Host/Origin loopback; POST JSON, limites por rota; erros 403/415/413/404; parâmetros por operação | GET state/health pode abrir DB; testes de pesquisa GET fazem rede; REQUEST_LOCK serializa chat/propose/improve, não toda a app | HTTP 200 não implica inferência feita; POST não tem token de idempotência | sem deadline próprio de fila/body e sem cancelamento de operação por fechar browser | 400 erro de domínio, 502 fornecedor HTTP, 503 transporte/cobrança incerta, 500 tipo interno; T01/T03. H: pedidos duplicados e espera por lock |
| S05 Conversa — [generate](../server.py#L608) | validar → saudação/sem web ou pesquisa → contexto → orçamento → inferência → faturar/classificar → guardar resposta; saídas antecipadas/falhas | projeto/files externos rejeitados; modelo conhecido; saudação estrita desliga pesquisa; pedido web explícito sem fontes termina sem fornecedor | pesquisa/notas podem ser gravadas antes da inferência; custo/diagnóstico antes do chat; user+assistant/sources/quality só com texto final | repetir pedido é nova tentativa, pode cobrar e duplicar chat; nenhum request ID | sem cancel; erro de transporte tem resultado remoto incerto; reload recupera só histórico committed | resposta normal tem chat_id/model_status/cost; saída DDG não tem chat_id. T03/T04; H: perda de resposta HTTP depois do commit |
| S06 Orçamento/contabilidade — [usage_cost](../server.py#L551), [reserve/commit](../server.py#L705), [propose](../server.py#L754) | elegível/bloqueado → tentativa → custo provider ou estimate → mês contabilizado; cobrança remota desconhecida se transporte falhar | soma+reserva ≤ cap local; valores de custo válidos e tokens conservadores; cap não garante limite financeiro | tabela cost; cobrança sem texto também persistida; proposta regista custo antes de validar JSON | não há refund/dedup automático; chamadas diretas a generate fora do handler não ganham REQUEST_LOCK | timeout não prova custo zero; ação humana consulta Activity antes de repetir | cost_source e custo local separados de gastos reais; T03. H: falha DB após resposta remota/custo, concorrência de outros processos |
| S07 Transparência — [classify/record/state](../nova_transparency.py#L8), [visible_answer](../server.py#L586) | resultado → answered/filter/refusal/token_limit/provider_error/empty/invalid | classificação por estrutura, não opinião/palavras controversas; raciocínio interno não vira texto final | últimos 100 diagnósticos, category/finish_reason/cost_usd; sem prompts/chaves | novo pedido gera novo diagnóstico; não retenta nem desbloqueia fornecedor | sem timeout próprio; herda transporte; falha sem texto pode já ter custo | contagens técnicas não provam ausência de restrições. T03/T11; ramo lab não regista toda a mesma transparência do chat (C) |
| S08 Transporte DDG — [ddg_search](../server.py#L290), [_curl_ddg](../server.py#L247) | ddgs opcional → HTML → Lite; erro de transporte urllib → curl nesse endpoint; sucesso/sem resultados | 403/429/HTTP não usa curl para contornar; tamanho e URLs limpos; sem resultados não é pesquisa bem sucedida | lista efémera de resultados e razões agregadas; persistir só por caller | cada pesquisa repete rede; fallback limitado, não retry de modelo | ddgs 9 s, urllib 10 s, curl limites próprios; sem cancel global | engine/error/result_count; T04; H: latência acumulada e mudanças no HTML upstream |
| S09 Parser DDG — [DDGHTML](../server.py#L165) | fora/título/snippet, profundidades → resultado fechado | classes HTML/Lite conhecidas, URL HTTP(S), título não vazio | acumula title/href/snippet/results só em memória | nova instância por página; HTML malformado pode não produzir resultados | fim do documento, sem timer; fallback externo decide próximo endpoint | T04 parsers; lacuna: fuzz de nesting/HTML inválido e contratos futuros DDG |
| S10 Página HTTPS — [_safe/resolve/redirect](../nova_research.py#L39), [read_article](../nova_research.py#L139) | URL/DNS válidos → urllib/curl → content type/extração → read/read_partial; falhas → unavailable | HTTPS/domínio público, credenciais e IP direto negados; redirects mesmo domínio e DNS público; curl IP fixado | read_status/read_at/published_at/page_excerpt/read_error; até limites definidos | leitura repetida pode alterar conteúdo/datas; nunca executa HTML/JS | urllib 9 s, curl subprocess 14 s; sem cancel; unavailable permite tentar outra fonte | T04; risco DNS TOCTOU de urllib já reconhecido no código (H), não bypass demonstrado |
| S11 Parser/extrator de artigo — [Extractor](../nova_research.py#L92) | ignorar/fora/dentro main/article/title, contadores; metadata inicial → compressão → excerto | tags ignoradas; prioriza main se >300 chars; read_article exige ≥250 chars | conteúdo transitório e data declarada; limitado a 5200 chars; data não validada como facto | parsing determinístico para fixture igual; múltiplas datas usa primeira | sem timer próprio; erro volta a unavailable no caller | T04 extração/scripts; lacuna HTML adversarial e datas enganadoras |
| S12 Investigação multi-query/fontes — [collect](../nova_investigate.py#L40), [read_sources](../nova_research.py#L204) | query/followup → dedup/ordem → tentativas por domínio → sucesso parcial/total ou snippets | até 8 fontes, 4 leituras úteis e tentativas limitadas; um domínio por ciclo; candidato oficial não é verdade | searches e estados por fonte; HTTP só recebe resultados finais | repetição é nova pesquisa; chave dedup ignora query string (C), pode juntar recursos distintos (H) | tentativas falhadas não consomem quota de sucessos; sem deadline agregado/cancel | T04/T11; `snippet_only` inclui não tentada por limites, não só falha; falta reason_code dessa decisão |
| S13 Notas/proveniência — [store_research](../server.py#L415), [knowledge_relevant](../server.py#L435), [store_article_reads](../server.py#L452) | snippet datado → tentativa de leitura → texto/erro; relevante/obsoleto; clear/eviction | até 6 snippets por store, 300 notas, seleção lexical; página lida não valida facto | knowledge UPSERT topic/url; fetched_at/read_at/published_at separados; memórias independentes | upsert não duplica chave; atualiza snippet sem apagar automaticamente excerto anterior (C) | sem TTL de nota; clear é explícito; nova pesquisa recupera dados | T02/T04. H: UI que usa apenas read_at pode marcar tentativa falhada como página consultada |
| S14 Investigação periódica — [learning_enabled](../server.py#L384), [learn_cycle/worker](../server.py#L508) | global ativada/desativada; tema enabled e novo/devido → running → atualizado/erro → próximo ciclo | enabled ausente implica on; ≤12 temas, ≤2 por ciclo; intervalo 24 h salvo force; LEARN_LOCK local | settings, topics.last_run/last_error, knowledge; nenhum job running durável | adicionar tema usa INSERT OR IGNORE, mas cap é verificado antes; force pode repetir; erro também atualiza last_run | arranque 45 s, polling 3 h; toggle não cancela ciclo que passou o guard; Android pode matar | T05. H: toggle/clear/delete durante ciclo, starvation de temas e interrupção antes do timestamp |
| S15 Memória — [extract/approve](../server.py#L479), [rotas](../server.py#L915), [ranked_memories](../nova_research.py#L231) | declaração explícita → candidata → aprovada ou rejeitada; memória manual → ativa → eliminada; seleção relevante | padrões/tamanho e rejeição de dados sensíveis na extração; aprovação exige candidata existente; manual é decisão explícita | memory_candidates e memories separadas; approve insere+remove em transação; memória vai ao contexto | dedup por conteúdo; 2ª aprovação falha ausente; delete/reject sem linha é no-op | sem expiração/cancel pendente; reload lista de DB; apagar memória não apaga chat | T05; H: cliques concorrentes, conteúdo sensível manual não segue filtro das candidatas |
| S16 Voto/correção — [save_feedback](../nova_qualityloop.py#L71), [UI](../index.html#L274) | sem voto → ±1 → voto atualizado; correção opcional → proposta de regra | assistant/chat_id válido, rating int, comentário ≤350; propose exige -1 e ≥12 chars | UPSERT response_feedback; proposta user_feedback:chat_id só cria/pode editar pending | voto último vence; regra aprovada/rejeitada não é silenciosamente alterada | prompt cancel não envia; sem timeout próprio; reload restaura voto | T06; H: ambos botões/abas em simultâneo, ordem de respostas UI pode diferir de DB |
| S17 Regras supervisionadas — [capture/decide](../nova_qualityloop.py#L122), [clear chat](../server.py#L957) | inexistente → pending → approved ou rejected; remove approved → rejected; ocorrência aumenta sem reaprovar | approve/reject só pending, remove só approved; tipo/ID; rejected não reaparece na lista | learned_rules com code/source/status/created_at; só approved entra prompt; clear rejeita pending com origem | repetir decisão recusa; recaptura aumenta ocorrências, mantém status | sem TTL; sem reabrir rejected; desativar não é delete físico | T06; `removed` não existe no schema. H: SELECT/UPDATE não condicional ao estado permite corrida entre clientes |
| S18 Upload em memória — [start/append/finish/cancel](../nova_uploads.py#L14), [rotas](../server.py#L902) | ausente → receiving(n/size) → completo → extração → importado/falha; cancelado/expirado viram ausente | 2 sessões, tamanho/ext, offset exato, chunk ≤256 KiB, total declarado; RLock; finish antes do total recusa | `_ACTIVE` e ficheiro temp; finish retira sessão antes de extrair, finally apaga original; resultado em attachments | append repetido recusa offset; start cria ID novo; finish repetido falha; cancel ausente devolve false | expira 30 min desde start, **não renova por chunk**; cleanup só start/append/finish; crash perde registo; sem status persistido | T07; C: ausente agrupa expired/cancelled/finished/restart, não há tombstone. H: ACK perdido, órfãos disco/reload e cancel durante extração |
| S19 Anexo/extração — [PDF/extract](../nova_files.py#L64), [add/remove](../nova_files.py#L140) | bytes válidos → UTF8/Poppler → texto ou erro → guardado → eliminado | 30 MB PDF/12 MB restantes, 150 páginas, 800000 chars, max 8 anexos; diagnóstico sintático sem executar | attachments ext/sha256/added_at; original só temp; legacy upload direto mantido | hash é descritivo, não dedup UNIQUE; repetir pode criar outro anexo; delete válido ausente no-op | Poppler 65 s, sem OCR; importação falhada exige nova seleção; não retoma stream | T07; H: check count antes INSERT entre conexões; perda de ACK finish pode duplicar em novo start |
| S20 Seleção/contexto de anexos — [build_context](../nova_files.py#L185), [chosenFiles](../index.html#L306) | guardado/não escolhido → selecionado → enviado como excertos → seleção limpa; removido da lista → seleção descartada | ≤3 IDs únicos positivos e existentes; limite contexto 21000, seleção lexical não compreensão | Set em JS, sem persistência de seleção; DB só leitura nesta fase via conexão com init | re-render filtra IDs; refresh/reload zera seleção; enviar de novo requer decisão | sem TTL de seleção; erro de ID pede atualizar; falha chat não garante limpeza da seleção | T07; C: não inferir acesso a ficheiro não escolhido; H: delete entre seleção e geração |
| S21 Proposta lab/validação — [propose_lab](../server.py#L754), [parse/check/create](../nova_codelab.py#L44) | pedido → inferência → custo guardado → JSON validado → pending; checks syntax_ok/error/not_verified | modelo/orçamento; 1–5 ficheiros, caminhos/ext/limites; node --check/AST só parsing | lab_proposals ID textual 20hex, files_json; checks não é estado de aprovação | nova proposta/nova chamada por repetição; sintaxe errada é reportada, não executada nem automaticamente rejeitada | Node 3 s e remoto 150 s; sem cancel/retry pago; JSON inválido pode já ter custo | T08/T03; C: proposta é committed antes de checks serem devolvidos; H: falha de check após commit |
| S22 Aplicação lab — [apply](../nova_codelab.py#L106) | pending + aprovação → pasta criada → applied/project_id; falha normal → remoção da pasta | approved is True, pending, nomes seguros, root sem symlink, destino novo | `projeto_<20 hex>` + ficheiros exclusivos 0600; UPDATE pending → applied | 2ª aplicação recusa; colisão no destino recusa; sem overwrite | erro Python remove dest; morte abrupta pode deixar pasta e pending; sem recovery automático | T08; H: filesystem/SQLite não atómicos, duas chamadas apply e interrupção; sem testes de power loss |
| S23 Auditoria lab — [audit/_valid_project](../nova_lab_audit.py#L35) | projeto applied → ficheiros declarados acessíveis → checks/issues ou recusa | project_id, DB de origem, ficheiros regulares sem symlinks/tamanho/UTF8; só declaração original | leitura/relatório estático; erros/warnings/info e suspected_secrets, sem programa executado | repetir não modifica projeto; reflete alterações humanas no disco | sem timeout agregado, herda check; ficheiro em falta não é criado | T08; H: alteração de ficheiro durante leitura; detector de segredo não garante ausência |
| S24 Revisão lab — [improve](../server.py#L881), [improvement_context](../nova_lab_audit.py#L116) | applied → confirmação envio → auditoria/contexto → nova pending → aprovação separada | approved_to_send is True, sem segredo detetado, ≤25000 chars, orçamento; original preservado | novo ID/novo projeto só se aplicado; custo em cost | repetir é nova inferência; nenhuma autoedição do projeto original | sem cancel após envio, sem retry automático; recusa antes do envio é local | T08; H: confirmação UI não impede dois pedidos; envio pago não será executado nesta missão |

## Matriz de transições — avaliação, instalação e interface

| ID / fluxo e evidência | Estados e eventos | Guards e transições inválidas | Efeitos / persistência | Repetição e idempotência | Timeout, cancelamento e recuperação | Observabilidade / testes / lacuna |
|---|---|---|---|---|---|---|
| S25 Probe/worker — [deterministic](../evaluations/engine.py#L95), [worker](../evaluations/worker.py#L151) | queued → processo isolado → passed/failed/unavailable; conjunto completed mesmo com falhas | target válido, ID/status JSON; sem rede/subprocessos no worker; módulo ausente → unavailable | DB temporária por probe, sem chave; só resultado sanitizado retido | cada probe é tentativa nova e independente; rerun não melhora modelo | processo 20 s; timeout/saída inválida → failed; sem cancel API | T09 e probes; completed significa terminou o conjunto, não passou tudo |
| S26 Captura/replay/modelo — [replay](../evaluations/engine.py#L139), [grade](../evaluations/engine.py#L116), [dataset](../evaluations/cases.json) | sem captura → not_run e score null; captura validada → replayed com amostras passed/failed | hashes, config, tipos, IDs/repetições, custos finitos; resposta ausente/error → falha; AST equivalence sem execução | só hashes de respostas/config/custos declarados; corpus fixo; origem externa não verificada | replay determinístico para artefacto igual; não chama modelo; erro de contrato não é modelo errado | sem inferência/timer de rede; ficheiros limitados; entrada errada → CLI 2 | T09; not_run não é falha nem inteligência melhorada; custo desconhecido null, não zero inventado |
| S27 Comparação — [compare](../evaluations/engine.py#L227) | baseline ausente / comparação válida / recusada; mecanismo e modelo separados | schema/suite/runtime/IDs e configurações compatíveis; replay em ambos para comparação de modelo | deltas/reasons em JSON; não altera baseline | comparar de novo é puro; não “aprova” release | sem timeout/cancel próprio; corrigir inputs e reavaliar | T09; mudança de disponibilidade não prova melhoria cognitiva |
| S28 Artefactos/CLI — [load/atomic](../evaluations/engine.py#L33), [main](../evaluations/engine.py#L281) | validar inputs → export prompts ou evaluate → relatório atómico; entrada inválida → error report | symlink/tamanho/JSON duplicado/NaN negados; revision exigida; expected não exportado | temp+fsync+replace para relatório; erro substitui sucesso antigo quando escrita é possível | output é sobrescrito, não append; falha de disco pode manter artefacto anterior (H) | sem timeout global; exit 0/1/2 distintos; verificar exit e kind antes de consumir | T09; lacuna: interrupção/disco cheio/artefactos parcialmente disponíveis |
| S29 Runner/smoke/fixture — [runner](../evaluations/run_tests.py#L25), [smoke](../evaluations/termux_smoke.sh#L3), [fixture](../evaluations/serve_browser_fixture.py#L14), [integração](../evaluations/test_installed_smoke.py#L22) | preparar offline → descobrir testes → resultado → avaliar; fonte Git ou installed-copy; fixture temp → loopback → terminada | rede externa bloqueada por audit hook; Node check/Poppler permitidos; offline antes de suite; fixture redireciona DB | runner escreve regression JSON; smoke termux-evaluation; fixture temp; isolamento DB depende de cada fixture de teste | rerun sobrescreve reports; sem git usa rótulo; hooks perduram no processo | integração limita 180 s; smoke não tem deadline total; abort não é rollback de qualquer escrita que um teste incorreto já fez | T10/T15. R: falta de isolamento anteriormente demonstrada; corrigir/rever PR #2 antes de declarar suite segura |
| S30 Preview/instalação — [plan](../termux_installer.py#L63), [install](../termux_installer.py#L125), [CLI](../termux_installer.py#L235) | preview → recusado ou apply → preparar backup → preparing → installed; iguais → unchanged; exceção normal → failed_and_reverted | destinos separados/conhecidos, sem symlink, schema original, parado; CLI apply só Termux ARM64 e explícito | backup código/modos/dados + backup API SQLite WAL; ficheiro substituído atomicamente, conjunto não | install igual devolve unchanged; novo pacote cria novo backup; preview não instala | sem timeout global/cancel; kill antes/depois de manifest pode deixar estado intermédio; sem auto-recovery | T12/T13; H: corrida com novo escritor/space/power loss; estado preparing não comprova cópia concluída |
| S31 Rollback — [rollback](../termux_installer.py#L179) | installed → validar integridade/vínculo → preservar pós-install → restaurar DB/ficheiros → rolled_back; falha/interrompido fica sem estado final próprio | backup ID/caminho/hashes/modes, sem edições e servidor parado; CLI --apply exigido | post-install.sqlite3 e post-install-data antes de repor versão anterior; manifesto final | 2ª execução recusa rolled_back; interrupção pode deixar cópia pós-install já existente e bloquear retry | sem cancel/retoma transacional; recuperação manual preservando pasta inteira | T12; C: `interrupted` não é valor persistido; H: rollback parcial e falha durante a própria compensação |
| S32 Chat UI — [send/load](../index.html#L368), [api](../index.html#L302) | idle → busy + mensagem local → espera → resposta visível → refresh secundário → idle; erro em qualquer await → mensagem Erro | busy impede envio só nesta página; texto vazio não envia; requests não têm AbortController | question apagada antes do pedido; user/wait só DOM; servidor persiste noutro momento; refresh reconstitui chat committed | novo envio não tem dedup entre páginas; mensagem de erro/sucesso local não equivale a estado servidor | sem timeout próprio; fechar/reload perde espera e rascunho; servidor pode continuar; sem retry automático | C: mesmo catch cobre inferência e refresh posterior à resposta. T14 estático/browser básico; lacunas timeout/reload/múltiplas abas/refresh falhado |
| S33 Navegação/opções — [drawers/nav](../index.html#L374), [tools/nav/teclado](../index.html#L382) | nav/tools/drawers open/closed; research on/off, deep habilitado/disabled; análise; teclado móvel/físico | Escape/backdrop fecha; pesquisa controla deep; Enter só envia com pointer fine e sem composição IME | `nova_web_on` em localStorage; restantes seleções/aberturas em DOM; chosenFiles Set | abrir/fechar repetível; deep checked pode persistir em DOM mesmo disabled, research decide servidor | sem timeout; reload mantém web apenas; sem reentrada remota | T14; H: storage indisponível, retorno de foco de drawers, combinações de painéis e orientação/IME |
| S34 Lab UI — [currentLab/audit/improve](../index.html#L400), [generate/apply](../index.html#L441) | vazio → proposta a preparar → preview/currentLab → aprovação → aplicada/erro; auditoria separada | generate/apply desativam só o próprio botão; improve tem confirmação; currentLab necessário | ID/preview no JS; DB mantém proposta, mas refreshLabProjects mostra projetos, não retomada de pending | refresh perde currentLab; proposal POST recuperável por ID se conhecido; improve não tem busy global | sem cancel/deadline; erro pós-paid não prova que proposta não existe; reload sem retoma automática | T08/T14; H: duas respostas improve fora de ordem substituem currentLab; selectedAuditProject não cria exclusão mútua |
| S35 Upload UI — [uploadBtn](../index.html#L325) | selecionado → start → chunk sequencial/progresso → extração → importado; erro → cancel best-effort → botão ativo | tamanho frontend e backend; ID local à função; não há botão Cancelar apesar de existir rota | progresso e input DOM; attachment durable só no finish; sucesso não seleciona documento automaticamente | não repete chunks; lost ACK → catch/finally, cancel pode chegar tarde; retry manual novo ID | fechar drawer não cancela; reload perde ID; fetch sem deadline; finally tenta cancel, erro é ignorado | T07/T14; C: não há retomada observável por reload. H: finish committed com HTTP perdido, UI pode dizer erro e original já importado |
| S36 Aprendizagem/memória UI — [renderLearning](../index.html#L344), [handlers](../index.html#L374) | carregar → lista; toggle pendente → refresh; learnNow busy → resultado; candidato aprovar/rejeitar → atualização | confirmações em deletes; learnNow desativa só seu botão; toggle rollback visual por refresh | listas derivadas de DB; checkbox otimista; estado em erro não é persistido | POST de votação/decisão pode não ser idempotente; handlers não bloqueiam todas ações em paralelo | sem cancel/deadline; catch do toggle pode falhar também no refresh | T05/T06/T14; H: enable global durante ciclo e respostas de refresh fora de ordem |
| S37 Render Markdown — [novaInline/novaMarkdown](../index.html#L158) | cursor por tokens/linhas: parágrafo/lista/tabela/quote/fence → DOM | teto 100000 chars, URLs HTTP(S), text nodes, sem HTML executável; fence até fecho/fim | apresentação em fragmentos DOM, sem mutação de dados/conteúdo original | render puro para input igual; sem streaming incremental | sem timeout; input incompleto torna texto/código até fim; reload renderiza histórico | T14; H: custo de parsing adversarial e diferenças de Markdown, não execução de propostas |
| S38 Auditoria de resposta/plano — [plan/evidence_report](../nova_intelligence.py#L43) | tipo de tarefa escolhido → métricas/evidência → sem_inconsistencias_mecanicas ou rever | anexos/código/pesquisa têm precedência; avisos por citações/proveniência; domínio primário não prova verdade | quality JSON por chat, lesson pending por erro mecânico; não treina pesos | avaliação repetível, não altera resposta automaticamente | sem cancel/timeout; ausência de evidência fica explícita | T11; H: heurística pode gerar falso positivo/negativo; zero alertas não é validação factual |
| S39 Scripts legados/diagnóstico — [instalar_termux](../instalar_termux.sh#L4), [testar](../testar.sh#L5), [diagnosticar](../diagnosticar_pesquisa.sh#L5) | ambiente Termux validado → pkg/pip → compilação; ou suite direta; ou sondas DNS/TLS/curl → relatório | legado exige pkg, mas não --apply/preview; testar.sh não instala guard offline; diagnóstico faz rede real | pacotes/data/logs ou relatórios stdout; não equivalem ao novo instalador/smoke | efeitos pkg/pip não são transação reversível; repetir diagnóstico repete rede | diagnóstico limites individuais; sem cancel agregado; script falha com set -e salvo exceções capturadas | T13 parcial; C: não executar estes scripts nesta auditoria. H: operador confundir legado com caminho RC seguro |
| S40 Clipboard/votos/diagnósticos UI — [copyReply](../index.html#L143), [feedback](../index.html#L279), [diagnósticos](../index.html#L365) | copiar → API clipboard → fallback textarea → sucesso por 1,8 s/erro; votos busy; testes busy → mensagem local | permissões browser, canRate por chatId salvo, confirmação regra; autocheck não chama fornecedor | aria-pressed/labels e mensagens DOM; votos em SQLite via API; diagnósticos locais não são chat committed | repetição copia de novo/voto upsert; dois botões não têm exclusão comum | timer de feedback visual só; sem timeout/cancel fetch; refresh perde mensagens locais | T06/T14; H: UI permite clicar voto em mensagem não guardada para depois explicar impossibilidade; clipboard/Android ainda não validado |
| S41 Parser de recursos lab — [HTMLLinks](../nova_lab_audit.py#L23) | refs vazio → acumular script/link/img/a; viewport/head false → true por tags | não navega URLs nem executa referências; viewport é presença de meta, não adequação de conteúdo | flags/lista efémeras usadas pelo audit; head é marcado mas não regressa a false | novo parser por HTML, sem efeito no ficheiro | sem timeout/cancel próprio; parser inválido gera warning no audit | T08; H: meta enganadora/nesting e refs dinâmicas não analisadas; isto não é teste de browser |
| S42 Harness de browser — [browser_smoke](../evaluations/browser_smoke.cjs#L6) | validar origem → lançar browser/contexto → checks UI sequenciais → screenshot/report → fechar; exceção → exit 1 | origem loopback, pedidos fora da origem abortados, erros JS acumulados; fixture deve ser sintética | reports/browser.json e screenshot; não chama modelos nem valida Android real | rerun requer fixture limpa para cenário equivalente; relatório só reescrito no sucesso | timeouts Playwright; finally fecha contexto/browser se execução entrou no try; sem recuperação de estado do servidor | T14/T10; C: um relatório anterior pode continuar no disco após falha, consumir junto com exit/proveniência; não executado nesta auditoria |
| S43 Histórico/limpeza — [history](../server.py#L108), [clear](../server.py#L958), [load](../index.html#L368) | chat committed → hidratar fontes/quality/voto → DOM; JSON inválido → fallback vazio; clear → sem chat/votos e pending com origem rejeitados | limite de histórico, origem HTTP válida; confirmação UI para limpar, sem mutex com geração | apaga chat_sources/chat_quality/response_feedback/chat; mantém memórias/notas e regras aprovadas | clear repetido no-op nos registos já apagados; geração que terminou depois pode repovoar (H) | sem timeout/cancel; reload restaura só o que DB reteve, não tentativa em voo | T01/T06/T08 persistência; H: corrida clear/commit e perda de associação pending; JSON vazio de fallback não prova ausência original de fontes |

## Cobertura existente identificada, não reexecutada

| Ref. | Testes reais e exemplos | O que não permitem concluir |
|---|---|---|
| T01 | [test_nova](../tests/test_nova.py#L67), [test_v06 API](../tests/test_v06.py#L88): HTTP loopback, health, tipos/seleção | não exercitam Android, múltiplos processos nem suspensão |
| T02 | [test_deep_research](../tests/test_deep_research.py#L58): migração v0.4; [test_original_contracts](../tests/test_original_contracts.py#L20): original preenchida/WAL/rollback | não provam isolamento de **todos** os outros testes; não usar a instalação como fixture |
| T03 | [test_provider_response](../tests/test_provider_response.py#L22): vazio/cobrança/sem retry/cap; [test_v092](../tests/test_v092.py#L39): filtros; [test_reliability](../tests/test_reliability.py#L85): offline antes da chave | respostas mocked não medem inteligência nem custos remotos reais; transporte perdido sem confirmação é incerto |
| T04 | [test_network_fallback](../tests/test_network_fallback.py#L34), [test_reader_fallback](../tests/test_reader_fallback.py#L23), [test_v071](../tests/test_v071.py#L13), [test_deep_research](../tests/test_deep_research.py#L29): DDG, parsing, fontes, SSRF, página parcial | mocks não testam DNS/TLS/anti-bot atuais do OPPO |
| T05 | [test_learning](../tests/test_learning.py#L33): ciclo e memória pendente; [test_deep_research](../tests/test_deep_research.py#L70): relevância; [test_reliability](../tests/test_reliability.py#L74): datas naive | sem scheduler Android real, corrida toggle/delete/ciclo e reload com in-flight |
| T06 | [test_v09](../tests/test_v09.py#L31): votos/decisões; [test_v091](../tests/test_v091.py#L22): botões no histórico | sem interleavings concorrentes de regras e votos |
| T07 | [test_v061](../tests/test_v061.py#L72): blocos/limites, [HTTP](../tests/test_v061.py#L137); [test_v06](../tests/test_v06.py#L18): anexos; [test_reliability](../tests/test_reliability.py#L65): expiração | não cobre todo o ciclo ACK perdido/finish concorrente/restart/orfãos/refresh; PDF real opcional não é teste no Android |
| T08 | [test_v07](../tests/test_v07.py#L50): proposta/aprovação; [test_v072](../tests/test_v072.py#L15): auditoria/revisão/segredos/symlink | sintaxe não é execução correta; falha elétrica FS+DB e respostas UI fora de ordem continuam lacunas |
| T09 | [test_evaluation_engine](../tests/test_evaluation_engine.py#L27): capturas sintéticas, falhas/hashes/tipos, AST, comparação e artefactos | 18 probes não são ensaio de modelos; código de propostas continua sem execução |
| T10 | [test_installed_smoke](../evaluations/test_installed_smoke.py#L22), [worker](../evaluations/worker.py#L151), [browser fixture](../evaluations/serve_browser_fixture.py#L14) | smoke instalado com pasta vazia não basta para excluir acesso/migração de DB real em todos os caminhos |
| T11 | [test_v08](../tests/test_v08.py#L21): plano/proveniência/quality; [test_v092](../tests/test_v092.py#L22): classificações estruturadas e diagnóstico local | métricas não são verificação factual nem transparência completa de qualquer fornecedor |
| T12 | [test_termux_installer](../tests/test_termux_installer.py#L19): preview/rollback/edits/schema/falha intermédia; [original_contracts](../tests/test_original_contracts.py#L20): WAL e ficheiros | sem power loss/ENOSPC/erro na compensação/servidor concorrente ou OPPO |
| T13 | [test_reliability](../tests/test_reliability.py#L54): launcher; [original_contracts](../tests/test_original_contracts.py#L65): porta ocupada | verificação estática de launcher não prova lifecycle Android e scripts legados não são RC installer |
| T14 | [browser_smoke](../evaluations/browser_smoke.cjs#L1), [test_v091](../tests/test_v091.py#L9), [index](../index.html#L368) | smoke de UI não percorre todas as transições, acessibilidade, falhas parciais, navegação/retoma e concorrência |
| T15 | [SearchPatchTests.setUp](../tests/test_research.py#L11), [NetFallbackTests.setUp](../tests/test_network_fallback.py#L11) | fixtures adicionadas no PR #2 não encerram os tópicos de segurança nem introduzem defesa SQLite global no runner |

## Defeitos conhecidos, comportamentos comprováveis e riscos

| Prioridade / estatuto | Evidência e consequência | Tratamento proposto |
|---|---|---|
| Bloqueante R | revisão PR #2 demonstrou que testes offline podiam abrir/inicializar/gravar SQLite da instalação; patches de fixtures existem em aff916e, tópicos ainda abertos | fechar no PR #2, com guard de acesso SQLite real, fixture por teste e prova com DB sintética previamente preenchida; nenhuma alteração aqui |
| Alta H | cancel/reload/timeout depois de inferência ou finish não prova ausência de efeitos; não há idempotency key | não repetir operações com possíveis efeitos automaticamente; próxima ação deve consultar evidência existente ou pedir revisão humana |
| C, reprodução dinâmica pendente | `send()` mostra resposta e depois aguarda refreshFiles/refreshLearning dentro do mesmo catch; falha nesses GETs pode acrescentar “Erro” depois do sucesso | candidato B da ADR, não alegar que a inferência falhou; preservar chatId/resposta e tratar refresh como aviso |
| C | `send()` escreve “Chave configurada” depois de qualquer resposta 200, incluindo a saída gratuita DDG sem inferência; `configured` no servidor false também pode significar offline | não usar sucesso do chat como prova de configuração ou inferência; adiar mudança deste fluxo para outro escopo |
| C | `nu._ACTIVE` não retém cancelado/expirado/finalizado; `finish` remove o ID antes de extrair, não há query de estado | contrato novo tem de representar desconhecido/ausente com honestidade; não inventar histórico de sessão |
| C + H | cleanup só sob tráfego e timestamp não se renova; restart perde `_ACTIVE` e pode deixar temporários em disco | explicitar timeout desde início e necessidade de reiniciar seleção; ensaio de orphan cleanup separado, sem purga automática nesta intervenção |
| C | UI de notas usa `read_at` para “Página consultada”; read_article preenche read_at também em unavailable | diferença tentativa vs extração deve constar de futura investigação de UX; não tratar como prova de facto |
| C + H | manifesto de install tem preparing/installed/failed_and_reverted/rolled_back, mas sem fase de rollback durável; FS e DB não são transação única | não prometer restart seguro/rollback atómico; preservar cópias e exigir gate humano para interrupções |
| H | cliques/abas/processos concorrentes atravessam fronteiras de locks; exclusão Python só vale no processo e para rotas abrangidas | testes de interleaving dirigidos ao fluxo escolhido; não inventar mutex global nem migrar schema |
| C | parser/extratores e quality têm heurísticas, e `completed`, `ok`, `configured`, `read_at` têm significados diferentes | mapear semântica por fluxo; evitar “status” global que esconda essas distinções |

Não há reprodução nova de bugs de runtime nesta missão. “C” significa consequência
do código visível; “H” não será promovido a defeito sem teste vermelho em sandbox.
Os resultados Linux/CI anteriores do PR #2 não foram reaproveitados como prova de
segurança da futura implementação da Issue #3.

## Dois diagramas para as fronteiras de incerteza

```mermaid
stateDiagram-v2
    [*] --> ReceberBlocos: start válido
    ReceberBlocos --> ReceberBlocos: append no offset esperado
    ReceberBlocos --> Pronto: received igual size
    ReceberBlocos --> Ausente: cancel ou expiração observada
    Pronto --> Extrair: finish retira ID da memória
    Extrair --> AnexoPersistido: extração e commit
    Extrair --> Ausente: erro e limpeza
    Pronto --> Ausente: cancel ou expiração observada
    AnexoPersistido --> [*]
    note right of Ausente
      Ausência não identifica a causa.
      Restart perde sessões; não prova cleanup do disco.
    end note
```

```mermaid
sequenceDiagram
    participant UI
    participant Chat as generate
    participant DB as SQLite
    UI->>Chat: POST chat
    Chat->>DB: custo e diagnóstico
    Chat->>DB: resposta e fontes
    Chat-->>UI: resposta e chat_id
    UI->>UI: mostra resposta
    UI->>Chat: GET files / learning
    Chat--xUI: falha no refresh
    Note over UI: catch comum pode mostrar Erro após sucesso
    Note over UI,DB: repetir inferência não é uma ação segura automática
```

## Condições para prosseguir

1. Segurança do PR #2 encerrada e revisão/commit estável identificados; esta
   auditoria será reconciliada com o diff até essa base, sem integrar antes.
2. Reproduzir em dados sintéticos as lacunas escolhidas; se houver regressão,
   parar a intervenção e reportar o gate, não contornar guards/limites.
3. Só então criar branch/PR draft de implementação, um fluxo apenas, com
   regressões offline protegidas contra SQLite/credenciais reais e sem rede
   externa, chamadas pagas, novos pacotes ou serviços.
4. Reportar separadamente auditado, implementado, testado Linux/CI e validado
   no OPPO. A última categoria exige evidência humana do telefone e está pendente.

## Verificação desta entrega documental

Verificados estaticamente 43 IDs consecutivos, 126 referências locais com linhas
existentes, os 15 grupos de cobertura e a aritmética da ADR. Foram indexados por
hash em scratch 47 ficheiros permitidos de código/testes; nenhuma importação de
runtime, leitura de SQLite ou suite. `git diff --check` passou. O diff desta branch
contra aff916e contém somente este documento e a ADR. O commit documental usa
`[skip ci]` intencionalmente: não é aprovação dos testes nem substitui o gate de
isolamento SQLite. Os relatórios anteriores continuam históricos, não novos
resultados desta auditoria.
