# NOVA OPPO — baseline canónica candidata

Data: 2026-11-10. Estado: **candidata de desenvolvimento**, não instalação, merge ou release real confirmada.

## Proveniência

- Servidor efetivamente observado no OPPO pelo proprietário:
  `7e3d60017b81b8f4722c049dc50f6353ed0798288a06af5df414cf3c1392c297`.
- O hash coincide exatamente com o SHA-256 dos bytes do `server.py`
  de `feat/nova-upload-state-ux-dx-ax` (PR #4), verificado contra
  o repositório privado.
- Este branch parte do runtime PR #4: preserva `upload_state`,
  funcionalidades e contratos, incluindo a identificação da aplicação.
- Aplica a correção de pesquisa irrelevante sobre capacidades da NOVA:
  `docs/SELF_CAPABILITY_SEARCH_REGRESSION.md`.
- Integra a interface aprovada UI V3 **sobre o HTML original do PR #4**:
  foram conservados todos os bytes do JavaScript original de upload e a
  parte antiga da folha de estilos, acrescentando exclusivamente o tema
  monocromático e seis mudanças de apresentação HTML previamente testadas.
- Não fazer merge direto dos PR #4 e #5 sem reconciliação de `index.html`:
  divergem na lógica de upload. Este branch é a reconciliação explícita.

## Limite de certeza

O usuário confirmou uso visual da UI V3 no OPPO, mas **não recebemos o
hash atual do seu `index.html`**, nem de todos os nove módulos locais.
Assim, o branch não deve ser apresentado como espelho byte a byte de toda
a pasta instalada. A aplicação em execução não foi alterada por estas
operações remotas no GitHub.

## Comandos de auditoria NÃO destrutiva no OPPO

Estes comandos criam apenas um checkout isolado da versão candidata,
executam testes com mocks e imprimem um relatório de SHA-256 de código.
Não abrem dados privados, não lêem `data/` e não acionam OpenRouter.
Nunca publicar chaves, histórico, base de dados ou logs.

```bash
cd "$HOME"
test ! -e "$HOME/nova_canonical_source" || { echo 'Checkout já existe; não sobrescrever'; exit 1; }
git clone --single-branch --branch release/nova-oppo-pr4-ui-v3-candidate \
  https://github.com/Fabiotrindade89/nova-ai-oppo-private.git nova_canonical_source
cd "$HOME/nova_canonical_source"
NOVA_OFFLINE=1 python3 evaluations/run_tests.py
python3 tools/oppo_baseline_report.py --target "$HOME/NOVA_V1_APP" \
  > "$HOME/nova_baseline_readonly.json"
python3 - <<'PY'
import json
from pathlib import Path
x=json.loads((Path.home()/'nova_baseline_readonly.json').read_text())
print('SERVER_MATCH:',x['server_matches_candidate'])
print('NINE_MODULES_PRESENT:',x['nine_modules_present'])
print('UI_MARKER:',x['ui']['theme_marker'])
print('INSTALLED_JS_MATCHES:',x['ui']['javascript_matches_candidate'])
print('EXACT_CODE_BASELINE:',x['ready_to_claim_exact_git_baseline'])
print('DATABASE_EXISTS:',x['database_present'])
PY
```

É normal o servidor atual ter um hash diferente da candidata: esta branch
inclui agora a nova correção de pesquisa. A equivalência exata
de `server.py` só deve ser esperada após instalação futura autorizada.

Não executar `termux_installer.py --apply` sobre `NOVA_V1_APP` sem
um plano de migração aprovado, backup consistente e serviço parado.
Não copiar manualmente o servidor do repositório para cima do instalado.

## Gates de promoção e futuras atualizações Codex

1. CI offline e smoke da instalação sintética aprovados no SHA exato.
2. No OPPO, o relatório de proveniência não deve revelar módulos inesperados.
3. Validar que o JavaScript da instalação corresponde ao da candidata,
   ou reconciliar diferenças antes de atualizar; preservar a UI V3.
4. Testar pesquisa normal, pesquisa explícita, perguntas sobre a NOVA,
   upload PDF/TXT, reabertura de conversa, memória e teclado no aparelho.
5. Backup SQLite WAL consistente e rollback em pasta isolada; sem publicar
   `data/` no GitHub. Instalar só mediante autorização no dispositivo.
6. Codex trabalha a partir desta candidata, em branches separadas, com
   PRs pequenos, testes offline, zero custo de API durante desenvolvimento
   e revisão antes de cada publicação.

Nenhuma ligação específica a NEXUS, FM26 ou qualquer outro projeto local;
nenhuma autorização para execução de código desconhecido, trading real,
treino autónomo dos pesos ou chamadas pagas de teste.

## Atualização operacional futura apenas da pesquisa (reversível)

O utilitário `tools/apply_self_routing.py` foi concebido para a versão
**exata** do servidor PR4 ainda ativo no OPPO. Exige o hash original
`7e3d60017b81b8f4722c049dc50f6353ed0798288a06af5df414cf3c1392c297`
e o hash do candidato
`bfc313d499ed0e3487a6a1d0b90813276f9f54f1ee483918b1553a0cb91746a2`.
Se houver alterações, recusa. Modifica exclusivamente `server.py` mediante
`--apply` com o processo parado, cria cópia com identificação do hash em
`.nova-code-backups/` e oferece rollback explícito. Não atualiza HTML, dados
SQL, credenciais, código de outros projetos ou configuração.

**Não confundir desenvolvimento com deploy:** nenhuma chamada remota ao
telemóvel, atualização automática, mudança de rede ou pedido OpenRouter é
executado por este utilitário. A aplicação exige validação manual no OPPO.
O caminho recomendado, só após verificar os testes no commit exato:

```bash
cd "$HOME/nova_canonical_source"
python3 tools/apply_self_routing.py --target "$HOME/NOVA_V1_APP"
# Apenas se a pré-visualização confirmar o hash PR4 e com autorização:
# NOVA_PORT=18767 bash "$HOME/NOVA_V1_APP/parar.sh"
# python3 tools/apply_self_routing.py --target "$HOME/NOVA_V1_APP" --apply
# NOVA_PORT=18767 bash "$HOME/NOVA_V1_APP/iniciar.sh"
```

Caso seja necessário reverter, parar o servidor, identificar o nome do backup
apresentado na atualização e executar o utilitário com
`--rollback server-NOME_COMPLETO.py --apply`, voltando a iniciar o servidor
depois. Não restaurar `data/` para reverter esta alteração de código.
