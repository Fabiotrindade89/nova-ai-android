# NOVA OPPO — reconciliação das máquinas de estados e escolha UX/DX/AX

Data: 2026-11-10. Referência desta revisão: `fix/nova-self-description-memory-accuracy` (PR #9, commit `18591e013704e1720fef801c9e4c1f4753253529`).
**Só GitHub/CI**: não executado no OPPO, sem rede externa na suite, sem chamadas OpenRouter pagas e sem alterações ao diretório `data/`.

## A. Inventário completo conhecido

O [inventário base](STATE_MACHINE_AUDIT.md) documenta **43 fluxos de estado S01–S43** com:
estado inferido, transições e guards, efeitos persistentes ou temporários,
repetição, cancelamento e timeout, riscos, evidência por ficheiro/linha e testes.
A auditoria original foi sobre outro SHA e as posições de linha são históricas.
O total de 43 é uma classificação técnica, **não prova matemática de que não
existam mais micro-estados, especialmente no Android e em bibliotecas externas**.

| Domínio de estados | IDs do inventário | Quantidade | Estado/reconciliação atual |
|---|---|---:|---|
| Serviço, persistência e fronteira HTTP | S01–S04 | 4 | scripts/start, WAL, chaves/offline, validação de origem e JSON |
| Chat, orçamento, pesquisa, proveniência | S05–S13 | 9 | mantém pagamento antes da gravação de `chat`, sem journal que prove resultado de resposta HTTP perdida |
| Aprendizagem, memória, feedback, regras | S14–S17 | 4 | `history()` SQLite e contexto parcial; correção de autodescrição do PR #9, sem migração |
| Upload, anexos, laboratório | S18–S24 | 7 | PR #4 acrescentou `upload_state` aditivo; JavaScript PR #4 preservado na UI V3 |
| Avaliador, instalação/rollback | S25–S31 | 7 | suíte offline e patcher de hash guardado adicionam subestados de revisão/recusa |
| Interface e história | S32–S43 | 12 | S32 já separava erro no refresh após resposta confirmada; ainda faltava observabilidade no ACK perdido |
| **Total inventariado anteriormente** | **S01–S43** | **43** | Confirmar no OPPO continua um gate separado |

## B. Diferenças e riscos na candidata atual

| Fluxo | Evidência atual (branch de auditoria, linhas aproximadas) | Transições/guards observados | Risco/lacuna |
|---|---|---|---|
| S05/S06: inferência/custo/chat | `server.py` `generate` L730–889, `do_POST` /api/chat L1039–1046 | preflight → pesquisa opcional → inferência remota → contabilizar custo → persistir chat → resposta JSON | **Comprovado por código**: sem journal/idempotency key; se a ligação falha, o cliente não sabe se houve cobrança/commit. Não afirmar falha financeira nem repetir automaticamente |
| S08/S12: pesquisa | `server.py` / `nova_investigate.py` | DDG/HTML/Lite/curl; nenhuma pesquisa automática em perguntas claramente sobre a própria NOVA | Falha anterior de fontes irrelevantes foi observada pelo utilizador; teste real de perguntas gerais ainda necessário |
| S15/S43: memória/histórico | `server.py` `history` L109, `generate`, `_self_capability_prompt_history` L346 | guardar SQLite → recuperar subconjunto → suprimir do prompt apenas autodescrições contraditórias | não confundir memória do modelo com persistência da aplicação; respostas reais ainda podem falhar |
| S18/S19/S35: upload | `nova_uploads.py` L38–95, `server.py` `upload_state` L233, `index.html` upload | receiving/ready_to_finish/imported/not_active; allowed_actions e reason_codes aditivos | ACK perdido após finish continua `unknown`; ausência de sessão não prova cancelamento, mas a UI já orienta inspeção |
| S30/S31: instalar/reverter | `termux_installer.py` L63/125/179, `tools/apply_self_routing.py` L54/99/121 | preview → apply com guards → backup → installed/rollback; hashes/porta/servidor parado | origens diferentes são recusadas. Sem ensaio de corte de energia ou prova do filesystem real do OPPO |
| S32: entrega de chat | `index.html` `send` L629, `chatDeliveryReceipt` L590 | idle → busy → response received/committed; exceção do POST → unknown; só GET de histórico manual | **Escolha desta revisão**; o GET só mostra respostas guardadas, não prova qual tentativa originou o registo |
| S33: seleção/teclado/menu | `index.html` tool settings, drawer e textarea | menu/open-close, busy, pesquisa on/off, escolha de documentos | validação de teclado Android e escala de texto é obrigatória, não coberta pela suite Linux |
| Novo subfluxo do PR #7/#9: capacidades próprias | `server.py` L278, L328, L346 | pergunta autorreferente → pesquisa dispensada; histórico antigo enganador filtrado apenas do prompt; factos de runtime reforçados | limitações de classificação e obediência do modelo; não é um estado durável novo |
| Novo subfluxo operacional: patch seguro | `tools/apply_self_routing.py` | hash origem reconhecido → preview → aplicação com servidor parado e backup → rollback autenticado | hash diferente implica HOLD; não contornar para acelerar releases |

**Defeito demonstrado vs. risco:** a ambiguidade de HTTP decorre do código e
dos protocolos de rede, sem afirmar que o utilizador já sofreu cobrança dupla.
O erro de descrição de memória e a pesquisa irrelevante foram observados em
respostas fornecidas pelo utilizador. Timeout, reboot, corrida e perda do ACK
ainda não foram provocados no OPPO.

## C. Melhor decisão agora (não repetir a solução dos uploads)

O contrato `upload_state` da Issue #3 **já está implementado**.
Não reabrir essa funcionalidade nem criar framework de máquinas de estados.
O maior risco seguinte identificável a custo mínimo é **S32, resposta HTTP de chat
desconhecida**: a UI antes dizia «Não foi possível obter resposta», quando o
servidor podia já ter pago, gravado e tentado responder.

### ADR rápida — alternativas

Escala de 1 a 5 (maior = melhor); pesos UX 30%, DX 20%, AX 25%,
segurança/compatibilidade 15%, facilidade de testar 10%.
Pontuações são estimativas fundamentadas, não métricas observadas.

| Opção | UX | DX | AX | Segurança | Testabilidade | Total /5 |
|---|---:|---:|---:|---:|---:|---:|
| A. Framework universal + persistência de todos os estados | 3 | 2 | 4 | 1 | 1 | **2,55** |
| B. Journal de inferência/idempotency key no servidor | 5 | 4 | 5 | 2 | 2 | **4,05** |
| **C. Estado de entrega local + inspeção GET existente, sem retry** | **4** | **4** | **4** | **5** | **5** | **4,25** |
| D. Apenas texto de erro diferente, sem ação de recuperação | 3 | 3 | 2 | 5 | 5 | **3,25** |

**C escolhida.** B daria maior garantia futura, mas exigiria ligar a operação
paga a uma transação/journal no SQLite, novos IDs, migração e decisões
de recuperação após queda do processo: não cabe numa intervenção de baixo risco.

### Contrato da projeção local, não API pública

`chatDeliveryReceipt(response)` deriva um objeto sintético e somente de
apresentação: `version=1`, `status`, `reason_code`,
`allowed_actions`, `source`, `cost_usd`.
Estados:

- `committed`: resposta HTTP contém `chat_id` inteiro positivo; mostra
  resposta, não repete POST.
- `response_received`: resposta HTTP chegou sem `chat_id` persistido
  (p. ex. pesquisa explícita indisponível); não inventar commit.
- `unknown`: erro na tentativa de POST, seja transporte, parsing ou erro HTTP.
  Custo desconhecido `null`. `allowed_actions=['inspect_history']`:
  botão lê exclusivamente `GET /api/state` **mediante toque do utilizador**.
  Exibe as duas últimas respostas guardadas, sem as associar à tentativa perdida.

**Não** grava nova tabela, historial de tarefas, token, mensagens de sistema
ou dados permanentes. Não expõe endpoint novo. A pesquisa no histórico não
reenvia `POST /api/chat`; o utilizador continua a decidir manualmente o
que fazer após verificar. Em caso de histórico sem resposta ou GET falhado,
mantém explicitamente `unknown`. Nenhuma afirmação de custo zero, rollback
de cobrança ou retry seguro.

### Benefício multidimensional

- **UX**: distingue falha de apresentação/ligação de falha comprovada do
  serviço; ação clara e visível apenas quando necessária.
- **DX**: `status` e `reason_code` são estados testáveis, sem parsing de
  mensagens e sem acrescentar estados duráveis paralelos.
- **AX**: consumidores/agentes podem usar o mesmo protocolo conservador:
  sucesso confirmado por `chat_id`, `unknown` implica consulta de
  histórico e **não autoriza** nova inferência automática.
- **Risco controlado**: alteração somente em `index.html`, nenhum byte
  novo em `server.py`, `nova_*.py`, SQLite ou gastos.

## D. Gates e evidência

1. Testes estáticos `tests/test_chat_delivery_ui.py` confirmam uma só chamada
   `POST /api/chat` por envio, estado `unknown`, consulta GET e não retry.
2. Smoke com Chromium opcional intercepta **sem fornecedor** a perda de resposta,
   confirma botão/estado, inspeção GET sem novo POST e resposta com `chat_id`
   confirmado; não reproduz cobrança real ou corte de energia.
3. CI `evaluations/run_tests.py` e `evaluations/test_installed_smoke.py`
   precisam passar no SHA exato deste PR, com dados sintéticos e `NOVA_OFFLINE=1`.
4. No OPPO: validar teclado, falha de ligação, histórico, upload e resposta normal;
   rollback do HTML e comparação de hash antes de instalar.
5. Enquanto isso, **PR draft, sem merge, sem deploy, sem chamadas pagas**.

Não existe garantia absoluta «sem quebrar nada»; os testes minimizam risco mas
não substituem ensaios de comportamento real no Android.
