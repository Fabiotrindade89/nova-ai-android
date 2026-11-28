# NOVA — consolidação de 10 de novembro de 2026 e atualização do OPPO

## Objetivo
Promover numa única base GitHub as melhorias de qualidade, segurança SQLite
offline, uploads UX/DX/AX, interface V3 monocromática, correção de pesquisa
sobre a própria NOVA, autodescrição da memória e gestão do resultado incerto
de mensagens de chat. O PR final incorpora a árvore de código PR #2 → PR #4
→ PR #7 → PR #8 → PR #9 → PR #10. As melhorias visuais do PR #5 foram
reconciliadas no PR #8 (não efetuar merge direto do HTML do #5).

**Uma só atualização operacional**, não instalar os PRs sequencialmente.
A instalação ativa no OPPO não é alterada por merges no GitHub.

## Limite da mudança operacional
O diff entre a base operacional PR #4 e a candidata atual toca no runtime
apenas em `server.py` e `index.html`. Os nove módulos `nova_*.py`
permanecem compatíveis e o atualizador exige igualdade byte a byte antes de
qualquer escrita; desconhecidos são HOLD. Bases de dados, documentos, memória
SQLite, chaves, logs, scripts de arranque, Cron, NEXUS e FM26 não são tocados.
O checkout Git contém todos os testes, documentação e avaliações.

A fonte deve ser obtida por GitHub (repositório privado) numa pasta nova e
confirmada por SHA de commit da release; o comando de Git pode exigir
autenticação do utilizador no Termux. Não colocar tokens em mensagens.

## Versões reconhecidas
**Servidor** (SHA-256): PR #4 `7e3d6001...`, PR #8 `bfc313d4...`, PR #9
`75babd8e...` (já igual à release).

**UI** (SHA-256): PR #4 `5dc51f59...`, UI V3 conciliada `8e6a92cd...`,
release `9d997f9b...`.

Outros hashes são recusados por defeito. **Exceção rigorosa:** a UI V3
foi aplicada ao OPPO por um patch local, gerando um SHA de HTML completo
diferente apesar de conservar o JavaScript original. A ferramenta de release
aceita esse caso apenas se, após remover exclusivamente os caracteres entre
as etiquetas únicas `<style>` e `</style>`, o SHA-256 de todo o restante
HTML/JavaScript coincidir **exatamente** com a interface V3 histórica do
PR #8 (`42a170cd4a1e9491290c2bbc583b599add78a98eaf0a45ea8e9c548ea446bf04`).
Também exige os marcadores `NOVA MONO UI V2` e `NOVA COMPACT V3` dentro
do CSS. Qualquer mudança de JavaScript, DOM, atributos ou conteúdo fora do
CSS produz HOLD. O preview informa
`ui_provenance=historical_v3_dom_and_javascript_exact_css_only`.
É **verificação de origem**, não `--force`, nem aceitação de qualquer
HTML desconhecido. O backup guarda a versão local íntegra antes de substituir
pelo HTML consolidado.

Se a verificação estrutural também falhar, recolher apenas o hash e o diff
revisado; não forçar upgrade. A ferramenta não reescreve estados
desconhecidos.

## Passos seguros no OPPO

1. Guardar uma cópia da pasta `data/` no armazenamento privado pelo
   mecanismo de backup do utilizador, se desejado. Este atualizador não abre
   nem altera SQLite.
2. Obter o GitHub `main` consolidado numa pasta de fonte independente;
   nunca executar `git reset --hard` na instalação ativa.
3. No checkout, validar testes *offline* e verificar SHA do commit:
   `NOVA_OFFLINE=1 python3 evaluations/run_tests.py`.
4. Pré-visualizar sem mutação:
   `python3 tools/upgrade_oppo_release.py --target "$HOME/NOVA_V1_APP" --port 18767`.
   Se o resultado for `refused`, parar: **não usar `--apply`**.
5. Parar a NOVA pelo script da **instalação existente**:
   `NOVA_PORT=18767 bash "$HOME/NOVA_V1_APP/parar.sh"`.
6. Aplicar a atualização só se o preview e os testes passaram:
   `python3 tools/upgrade_oppo_release.py --target "$HOME/NOVA_V1_APP" --port 18767 --apply`.
   Retém os ficheiros anteriores e um manifesto em
   `NOVA_V1_APP/.nova-release-backups/update-*/`.
7. Iniciar pelo script existente:
   `NOVA_PORT=18767 bash "$HOME/NOVA_V1_APP/iniciar.sh"`.
   Validar `curl --max-time 5 -fsS http://127.0.0.1:18767/api/health`.
8. No navegador, verificar visual V3, texto e teclado Android, upload de
   PDF/TXT, seleção de documento, histórico, memória, pesquisa automática,
   pesquisa explícita e pergunta «Quais são as tuas capacidades?».
   Simular falhas de rede apenas em ambiente controlado, sem chamadas pagas.

## Recuperação sem tocar nos dados
Se for necessário voltar ao código anterior, **parar primeiro** o serviço.
Usar o identificador de backup impresso pelo passo 6:

```bash
cd "$HOME/nova_release_source"
NOVA_PORT=18767 bash "$HOME/NOVA_V1_APP/parar.sh"
python3 tools/upgrade_oppo_release.py \
  --target "$HOME/NOVA_V1_APP" --port 18767 \
  --rollback "update-IDENTIFICADOR_EXATO" --apply
NOVA_PORT=18767 bash "$HOME/NOVA_V1_APP/iniciar.sh"
```

A ferramenta recusa backup de outra pasta ou estado desconhecido. O rollback
restaura **somente** o HTML e servidor anteriores. Preserva a memória/SQLite,
o historial atual e os documentos guardados.

## Critérios de aceitação
- 0 chamadas reais a OpenRouter nos testes, 0 alterações de dados reais,
  0 alterações aos nove módulos, 0 instalação de pacotes;
- CI GitHub e smoke sintético sem falhas;
- preview mostra apenas versões reconhecidas;
- backup, aplicação e rollback testados em dados sintéticos;
- resposta real de modelo e ergonomia no OPPO testadas pelo proprietário.

Sem a última evidência, o estado é **release GitHub preparada; validação
operacional no OPPO pendente**, não «tudo funciona garantidamente».

## Release V4 (11-11-2026)

Esta atualização acrescenta Tavily com chave local opcional, os três modelos
gratuitos, o botão «Última mensagem», o progresso discreto e a consulta de
fontes/verificações apenas a pedido. Integra igualmente a correção de
identidade composta da PR #13. O atualizador de release mantém a allowlist
dos hashes anteriores, inclui agora os hashes completos da V4 e continua a
tocar apenas em `server.py` e `index.html`.

O SHA exato do commit GitHub será indicado após a CI final e o merge; nunca
executar `--apply` contra uma versão desconhecida ou sem passar os testes.
A chave Tavily é configurada *depois* da instalação por
`bash "$HOME/nova_release_source/tools/configure_tavily.sh"`; nenhum segredo
é enviado ao GitHub nem guardado no checkout. Sem chave nova, a pesquisa
DuckDuckGo mantém-se ativa mas pode continuar indisponível devido a HTTP 202.

O comprovativo de que a pesquisa Tavily funciona só pode vir de um teste
real no OPPO com a chave criada pelo proprietário. A CI testa as integrações
com mocks, nunca com credenciais reais ou chamadas a fornecedores.

## Release V4.3 — GitHub Benchmarks

Atualiza somente `server.py` e `index.html`; conserva módulos,
`data/`, SQLite, chaves e backups. Inclui gestor de modelos compacto,
consulta opcional do catálogo OpenRouter, semântica correta de limites,
exportação local sob confirmação e fix de estado sensível.
A revisão comparativa e limitações constam em
`docs/GITHUB_BENCHMARK_V43.md`.

No OPPO, validar:
1. `GET /api/health` e `GET /api/models/advice` sem inferência;
2. menu compacto, seleção explícita e filtro sensível;
3. limites: chave sem teto próprio **não** significa saldo ilimitado;
4. consulta a um modelo no catálogo só quando o botão for acionado;
5. exportação JSON confirmada pelo utilizador, sem memória/credenciais;
6. upload, pesquisa, chat e histórico anteriores preservados.
