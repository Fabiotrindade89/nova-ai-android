# NOVA — execução controlada da Issue #3 (UX + DX + AX)

Estado: **implementação proposta num PR draft; validação OPPO e revisão ainda pendentes**.
Referência de decisão: `docs/ADR-UX-DX-AX-STATE.md` na branch
`audit/nova-state-machines-issue-3`, baseada no snapshot `aff916e`.

## Âmbito implementado

- `server.py` projeta `upload_state` exclusivamente das respostas já confirmadas
  por start, chunk, finish e cancel. Não adiciona tabelas SQLite, IDs, rotas,
  limites, chamadas pagas, retry, serviço de background ou um segundo store.
- `index.html` apresenta percentagem recebida, pronto para conclusão e
  sucesso apenas quando o backend o confirma. Se o pedido de finish lançar
  erro de comunicação, não afirma que não houve importação: recomenda
  verificar a lista antes de tentar novamente.
- `tests/test_upload_state.py` cobre respostas e ações de cada estado,
  transições inválidas, repetição de finish e cancel, importação única, erros
  existentes e a orientação conservadora da UI.
- Os nove módulos `nova_*.py` originais não são alterados.

O estado adicional tem semântica conservadora:

| Estado | Prova disponível | Próximas ações |
|---|---|---|
| receiving | start aceitou sessão, ou chunk confirmado incompleto | append, cancel |
| ready_to_finish | contagem confirmada igual ao total | finish, cancel |
| imported | retorno confirmado de `nf.add_file_raw` e ID do anexo | inspect_attachments |
| cancelled | `cancel` devolveu `cancelled:true` | choose_again |
| not_active | `cancel` devolveu false; motivo específico desconhecido | inspect_attachments, choose_again |

O objeto `upload_state` é **aditivo** às respostas antigas e contém
`version`, `status`, `allowed_actions`, `next_step`,
`reason_code`, `recoverable`, `source`, `cost_usd`,
`received`, `total` e, em importações concluídas, `file_id`.

## Resposta factual direta — pequena melhoria adicional de UX

A observação manual da pergunta «Quem foi campeão do mundo em 2025?»
mostrou uma resposta factual extensa que abriu com contagens técnicas de
pesquisa. `server.py` já exigia responder diretamente, mas um estado de
proveniência posterior voltava a salientar a descrição da pesquisa.

A instrução de proveniência foi ajustada para colocar **a resposta concreta
primeiro** e os detalhes sobre pesquisas, limitações e fontes depois,
sem esconder fontes inacessíveis quando forem relevantes. Não se mudaram
modelos, parâmetros de geração, dados, limites ou contratos HTTP.

`tests/test_answer_priority.py` verifica que o contrato é efetivamente
enviado no payload, com rede/modelo simulados; **não demonstra que o modelo
remoto obedecerá**. A aceitação de UX exige uma pergunta real no OPPO e
revisão da resposta, com custo conscientemente autorizado.

## Limitações preservadas

- Não existe retoma automática de upload após reload ou morte do Termux.
- Falha ao receber resposta de finish não comprova se o anexo foi importado;
  consultar anexos antes de repetir continua necessário.
- Nenhum estado `extracting` de servidor é inventado: a UI pode dizer que
  aguarda extração, mas sem telemetry confirmada.
- `cancel` não desfaz extração/commit já iniciados.
- Erros de validação HTTP existentes mantêm status e texto; o objeto opcional
  é fornecido nas respostas bem sucedidas com dados suficientes.
- Com `NOVA_OFFLINE=1`, testes sintéticos não medem qualidade de respostas
  de modelos remotos nem custos reais.
- Esta intervenção não dá ao agente capacidade para executar ações; apenas
  descreve ações possíveis de forma estruturada.

## Validação e gates

1. CI Linux do **PR draft** e `evaluations/test_installed_smoke.py`.
2. Testes offline no OPPO com worktree separada e `NOVA_OFFLINE=1`.
3. Verificação manual no OPPO: TXT pequeno e grande, cancelamento/repetição,
   erro, reload e apresentação móvel.
4. Confirmar que a instalação operacional 0.9.2 não é modificada e que o
   instalador continua reversível. PR #2 mantém precedência.
5. Rever o diff do PR e manter a branch isolada até os gates estarem fechados.

**Não fazer merge/deploy automático nem tratar a passagem do CI como
aceitação de release.** Sem confirmação OPPO, a fase C está
`implemented/test-pending`, não `release-ready`.
