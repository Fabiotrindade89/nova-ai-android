# NOVA v1.0 RC1 — desenvolvimento validado, OPPO pendente

Referência exclusiva: `Fabiotrindade89/nova-ai-oppo-private`, branch
`feat/nova-v1-final-release`, PR #2. Baseline original:
`546c3a55d0165da4467b499c1f7dbfc650f8d329` (`baseline/oppo-v092-complete`).
A identificação HTTP/UI permanece 0.9.2 por compatibilidade; RC1 identifica este
pacote de correções e avaliação. Não houve instalação no OPPO, chamadas pagas,
acesso a dados reais, treino, autoedição ou integração com outros projetos.

## Correções após a validação manual no OPPO (a revalidar)

A revisão posterior ao candidato `d0b363e` corrige dois problemas observados na
instalação experimental, **sem alterar dados existentes ou os nove módulos
originais**:

- Saudações isoladas (`Olá`, `Ola`, `bom dia`, etc.) com pesquisa ativada por
  defeito não desencadeiam pesquisa DDG nem introduzem notas antigas de pesquisa
  no contexto de resposta. Um pedido explícito de pesquisa continua a pesquisar.
  As sete notas antigas do tema `Ola` não são apagadas automaticamente;
  se necessário, a limpeza deve ser decidida pelo utilizador na instalação
  experimental.
- O rodapé do Laboratório de código indica `data/lab/projects/` relativo à
  instalação que está em execução, em vez de citar a pasta fixa da v0.3.

Foram acrescentados testes em `tests/test_reliability.py` para o
comportamento das saudações, preservação da pesquisa explícita, ausência de
reutilização de notas antigas e caminho da interface. Os resultados
de `reports/*.json` documentam revisões anteriores e **não** certificam
estas correções por si sós. Verificar a CI do novo commit e repetir os testes
no OPPO isolado antes de promover a atualização. Nenhum teste confirma
melhoria do raciocínio ou factualidade do modelo remoto.

## Contratos e alterações

`evaluations/baseline_contracts.json` contém SHA-256 de `server.py` e dos nove
módulos originais, e todas as tabelas/colunas/tipos da DB original. Os nove
`nova_*.py` são byte a byte iguais à baseline. `server.py` preserva os contratos,
rotas, limites e versão. Não existe migração nova. Foram corrigidos apenas:

- bloqueio OpenRouter antes de ler a chave em `NOVA_OFFLINE=1`; `key()` devolve
  vazio neste modo, incluindo consultas HTTP de estado;
- pedidos explícitos de novidades param com custo zero se DDG falhar;
- datas SQLite antigas sem timezone interpretadas como UTC;
- notas com igual relevância ordenadas da mais recente para a mais antiga;
- tokens booleanos usam a estimativa conservadora em vez de 0/1;
- fontes não-dicionário, portas inválidas e caracteres de controlo rejeitados;
- launcher verifica e anuncia a porta `NOVA_PORT` (1024–65535).

O PR #1 foi consultado apenas para `evaluations/`, testes do avaliador e desenho
do instalador. Nenhum módulo reconstruído foi importado. O instalador foi
adaptado aos contratos originais, proteção de destino, cópia de ficheiros de
dados e ensaio WAL. A avaliação separa 18 probes determinísticos de 18 contratos
de respostas; todas as respostas de modelos reais permanecem `not_run`.
JSON tem versões, hashes de código/dataset/avaliador, categorias, falhas e custos.
Capturas sintéticas testam o avaliador, não são resultados de modelos reais.

## Matriz de evidência

Ambiente: Linux x86_64, Python 3.12.14. Ver `reports/*.json` para resultados
estruturados e `reports/baseline-legacy.txt` para a execução legada original.

| Requisito | Evidência | Resultado local |
|---|---|---|
| Nove módulos e SQLite originais | `test_original_contracts`, `baseline_contracts.json` | nove hashes intactos; DB preenchida preservada |
| Compilar/importar server | suites importam baseline/candidato; AST no instalador | passa |
| Suite original | `baseline-regression.json` | 126 testes; 2 falhas, 3 erros herdados |
| Suite candidata | `regression.json` | 161 testes, sem falhas/erros |
| Correções vermelho/verde | `reliability-red.txt`, `reliability-green.txt` | 8 casos; 6 falhavam, 8 passam depois |
| Ordenação de notas | `baseline-evaluation.json`, `candidate-evaluation.json` | freshness falha na baseline, passa no candidato |
| Motor e respostas | `test_evaluation_engine`, relatórios evaluation | 18/18 mecanismos; modelos `not_run` |
| DDG HTML/Lite e curl, SSRF | suites network/reader/research | mocks offline, sem acesso web real |
| PDFs, uploads e seleção lexical | suites v06/v061 | testes sintéticos; PDF mocked e Poppler quando disponível |
| Laboratório e aprovação | suites v07/v072/original_contracts | IDs textuais e `projeto_<20 hex>` preservados; sem executar propostas |
| Feedback e transparência | suites v09/v091/v092 | esquema e aprovação supervisionada preservados |
| HTTP | suites API loopback | rotas e persistência exercitadas em temporários |
| UI móvel e Markdown seguro | `browser.json`, `mobile-smoke.png` | Chromium 412×915, seis checks, sem erros JS |
| Smoke sem Git | `evaluations/test_installed_smoke.py`, `reports/installed-smoke.json` | instalação sintética sem `.git`, saída 0, revisão explícita, digest e modelos `not_run` |
| Instalar/rollback | installer/original_contracts | WAL, dados, projetos, idempotência, falha intermédia, symlinks, schema e porta ocupada |
| CI | `.github/workflows/offline.yml` | passou no GitHub em `1bbc692`; comandos também passam localmente |

As falhas legadas foram distinguidas: dois erros eram a falta de reconhecimento
de “novidades” quando DDG falhava. Um teste usava um mock SQLite que devolvia
`None` para consultas entretanto acrescentadas. As duas falhas restantes
procuravam dados web/notas no system prompt; a baseline já os colocava na mensagem
externa do utilizador. Os testes agora verificam os dados enviados em todas as
mensagens, preservando asserções de conteúdo e chamada única. Também foi atualizado
o texto esperado da recusa DDG para a mensagem que a baseline já devolvia.
Nenhuma cobertura foi removida. O guard offline foi adaptado para permitir
apenas o parser Node `--check -`, além de Poppler; não executa programas propostos.

## Reprodução no checkout de desenvolvimento

```bash
export NOVA_OFFLINE=1
python3 evaluations/run_tests.py
bash evaluations/termux_smoke.sh
# Integração adicional, apenas na fonte (fora da suite para evitar recursão):
python3 evaluations/test_installed_smoke.py
```

O runner bloqueia sockets externos e comandos arbitrários. Os testes usam DBs
sintéticas, fornecedores mocked e HTTP loopback. `NOVA_OFFLINE=1` bloqueia apenas
OpenRouter no runtime; não desliga DDG. O worker do avaliador bloqueia também rede
externa. Não usar uma pasta operacional como alvo de testes. A suite original
continua disponível no commit baseline para repetição sem adaptações.

UI opcional, com Playwright e Chromium já disponíveis, em dois terminais:

```bash
python3 evaluations/serve_browser_fixture.py
# Segundo terminal, na mesma pasta:
node evaluations/browser_smoke.cjs
```

A fixture usa DB temporária, porta loopback 18765 e projeto sintético aprovado,
sem worker de aprendizagem. O teste bloqueia requests fora dessa origem.
Ctrl+C na fixture remove os dados e termina o servidor de teste.

## Ensaio humano isolado no Termux ARM64

Não executar `instalar_termux.sh` da versão antiga para este ensaio: esse script
legado instala pacotes. Nenhum pacote ou serviço é instalado por esta RC.
Escolher nomes de pastas novos e confirmar que não correspondem à NOVA operacional.
Os comandos abaixo são passos humanos, não foram executados no telefone:

```bash
cd "$HOME"
test ! -e nova-v1-rc-source && test ! -e nova-v1-rc-test
git clone --single-branch --branch feat/nova-v1-final-release \
  https://github.com/Fabiotrindade89/nova-ai-oppo-private.git nova-v1-rc-source
cd nova-v1-rc-source
git remote get-url origin
git branch --show-current
git rev-parse HEAD
git merge-base --is-ancestor 546c3a55d0165da4467b499c1f7dbfc650f8d329 HEAD
export NOVA_OFFLINE=1 NOVA_PORT=18765
unset NOVA_DATA_DIR OPENROUTER_API_KEY
python3 termux_installer.py --target "$HOME/nova-v1-rc-test"
# Rever o plano antes de aplicar; a aplicação só funciona em Termux ARM64.
python3 termux_installer.py --target "$HOME/nova-v1-rc-test" --apply
cd "$HOME/nova-v1-rc-test"
bash evaluations/termux_smoke.sh
# Só depois dos testes: arranque manual, em primeiro plano, sem configurar chave.
NOVA_OFFLINE=1 NOVA_PORT=18765 python3 server.py
```

O destino instalado não contém `.git/` e não exige o executável Git para o smoke.
`reports/termux-evaluation.json` usa `source.revision="oppo-installed-copy"`;
`source.code_digest` continua a ser calculado a partir dos ficheiros instalados,
e `model.status` permanece `not_run`. Na fonte com metadados Git válidos, o smoke
usa o commit HEAD. Metadados ausentes/inválidos ou Git indisponível usam o rótulo
explícito, sem erro fatal e sem herdar a revisão de um repositório pai.
Os comandos Git acima destinam-se apenas à obtenção/verificação da pasta fonte.

O teste de integração instala em pasta temporária sem Git e executa o smoke real,
incluindo a suite offline e o avaliador; verifica saída 0, ausência de erro fatal
Git, revisão, digest exato e zero chamadas/custo. Antes da correção reproduziu a
falha de proveniência: o smoke devolvia 0 mas emitia erro Git e revisão vazia.
A evidência de regressão não é validação num OPPO real.

Confirmar no browser `http://127.0.0.1:18765/api/health`, versão 0.9.2, e testar UI
móvel. `data/` pertence à pasta de ensaio; não copiar credenciais nem dados reais.
Ctrl+C termina o teste em primeiro plano. O `server.py` original inicia o worker
DDG no arranque normal; não autorizar temas reais, nem inferir que offline significa
sem pesquisa web. Não usar `parar.sh` de outra instalação.

O instalador nunca inicia servidor ou instala pacotes. Recusa origem/destino
sobrepostos, servidor desconhecido, links simbólicos, tabelas/colunas/tipos
desconhecidos, PID registado vivo e porta selecionada ocupada. Usar a porta que a
instalação alvo usa: um processo sem PID e noutra porta não pode ser detetado com
certeza. Não arrancar escritores concorrentes durante instalação ou rollback.

## Recuperação e rollback

Guardar o identificador `backup` devolvido pela aplicação. Há backup dos ficheiros
de código anteriores, modos, cópia SQLite consistente via backup API (inclui
transações WAL committed), e ficheiros de `data/`. Não se copia WAL bruto.
Se existirem credenciais, o backup contém cópias locais sensíveis; nunca publicar
`.nova-backups/`. Neste desenvolvimento só foram usados dados sintéticos.

Depois de parar a instância de ensaio, executar a partir da pasta fonte:

```bash
export NOVA_PORT=18765 NOVA_OFFLINE=1
python3 termux_installer.py --target "$HOME/nova-v1-rc-test" \
  --rollback v1-IDENTIFICADOR_DEVOLVIDO --apply
```

O backup é vinculado ao caminho absoluto da instalação. Rollback recusa código
alterado após instalação e backup SQLite/código adulterado. Antes de repor dados,
guarda SQLite pós-instalação em `post-install.sqlite3` e restantes ficheiros em
`post-install-data/`, para recuperação manual sem perder as versões posteriores.
Não repetir um rollback interrompido às cegas: conservar a pasta inteira e rever
o manifesto. Falta de espaço, interrupção elétrica e falhas durante rollback
não são transações atómicas entre filesystem e SQLite; manter cópia externa antes
de qualquer ensaio com dados reais. O instalador não fornece migração de schemas
estranhos nem upgrades de runtimes diferentes da baseline/candidato conhecidos.

## Gates ainda abertos

- Execução e logs no OPPO/Termux ARM64, incluindo TLS/DNS/curl reais e PDF real.
- Permissões, armazenamento, interrupção do Android, UI/touch/teclado e rollback
  no aparelho. Nenhum teste Linux prova estes comportamentos no telefone.
- Confirmar CI na revisão final; a execução em `1bbc692` passou: run `42709812206`.
- Modelos reais: não ensaiados; exigem nova autorização explícita para custo.
  Não existe evidência de melhoria de inteligência, factualidade ou raciocínio.
- Readiness é RC de desenvolvimento. Não autoriza merge, deploy ou substituição
  da instalação operacional.
