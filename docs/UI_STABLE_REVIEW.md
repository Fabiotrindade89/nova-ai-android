# NOVA AI — revisão estática e melhoria visual da candidata estável

Data: 2026-11-10. Base de desenvolvimento: PR #2, commit `3e1929a049ee8ab0f374770f7d2752d5ab84ffe8`.
Mudanças visuais preparadas em `feat/nova-stable-ui-polish`.
**Estado:** proposta de interface, não release instalada. Sem acesso direto ao Termux/OPPO.

## Resultado do scan restrito

Foi inspecionado estaticamente o código de `server.py`, `index.html`,
`nova_files.py`, `nova_uploads.py`, `termux_installer.py`, workflow offline,
e relatório `docs/RELEASE_READINESS.md`. Não houve scan dinâmico no aparelho,
pentest, rede externa ou chamadas pagas.

Proteções encontradas no código de origem:
- HTTP limitado a `127.0.0.1`, validação de `Origin`/`Host` para POST e
  cabeçalhos de conteúdo/CSP/nosniff/frame denial.
- `NOVA_OFFLINE=1` impede leitura da chave e envio OpenRouter via `post_remote`.
- Instalador com plano por defeito, `--apply` explícito, backups SQLite e
  testes de WAL, isolamento de destino e rollback em fixtures sintéticas.
- UI utiliza `textContent` para nomes de anexos; não executa scripts de ficheiros.
- Sem adições a permissões de acesso aos projetos NEXUS ou FM26.

**Limites:** estas proteções são observações estáticas, não comprovativos de
ausência de vulnerabilidades. Ausência de execução no ARM64, de teste de
certificados/DNS/curl no Android, da recuperação real de backup, de análise
de versões/custos atuais do fornecedor e de avaliação de modelos reais.
Os resultados locais publicados no relatório da PR #2 são de uma revisão
anterior e devem ser repetidos no commit exato que for instalado.

## Alterações desta proposta

- Tema preto/cinzento/branco com identidade própria NOVA, tipografia,
  barras, composer, navegação, botões e drawers mais legíveis.
- Botão enviar de círculo para quadrado arredondado; botão ferramentas redesenhado, navegação em cartões, seletor de modelo e áreas de toque mais claros.
- Respostas mantidas em layout conversacional, sem alterar Markdown seguro.
- Correção visual específica: nomes longos de PDFs/anexos quebram dentro
  dos cartões; eliminação e notas mantêm áreas distintas.
- Espaçamentos e largura responsivos em ecrãs de 360 e 412 px; alvos de toque
  maiores nos painéis móveis; respeito pelas preferências de movimento.
- Alterações restritas a CSS e seis ajustes visuais de HTML no `index.html` (marcadores `NOVA MONO UI V2`/`NOVA COMPACT V3`); nenhuma alteração de rotas, dados,
  SQLite, credenciais, modelos, custos ou mecanismo de upload.
- Testes estáticos confirmam o tema monocromático e o novo desenho dos controlos.
- O smoke opcional do Chromium testa o cartão de ficheiro longo em 360/412 px,
  com regressão do fluxo de upload. Isto não substitui inspeção no OPPO.

## Gates antes da promoção à instalação principal

1. CI offline passa no commit exato: `NOVA_OFFLINE=1 python3 evaluations/run_tests.py`.
2. Smoke com Chromium/Playwright, se disponível:
   `node evaluations/browser_smoke.cjs`; sem erros JS e sem overflow.
3. Em `~/NOVA_V1_APP` (atual porta 18767), verificar histórico, memórias,
   ficheiros e configuração; fazer backup SQLite consistente **com servidor
   parado** e registar o diretório e manifesto do backup.
4. No OPPO: testar navegação/teclado Android, nomes longos de PDF, TXT real,
   PDF real, envio de excertos somente após seleção explícita, resposta de
   pesquisa pública e persistência após reinício.
5. Confirmar que a cópia em `~/NOVA_OPPO_AI_v0_3` não foi modificada;
   testar reversão em pasta isolada; verificar isolamento de NEXUS e FM26.
6. Só então publicar/promover; fazer instalação controlada com
   `termux_installer.py --apply`, sem sobrescrever dados à mão.
7. Confirmar gastos no fornecedor; o limite interno de 10 USD é uma
   estimativa auxiliar, não substitui o teto efetivo no OpenRouter.

## Política de manutenção

Após a promoção, fixes e novas funcionalidades via PRs pequenos, testes
offline, validação isolada no OPPO e rollback documentado. Nenhum merge ou
deploy automático de alterações produzidas por Codex, e nenhuma chamada paga
durante testes sem autorização explícita.

## Ajuste visual após feedback do proprietário (2026-11-10)

O tema verde foi rejeitado. A direção aceite é **preto/cinzento/branco**, botões
minimalistas e navegação moderna. A versão `NOVA MONO UI V2` redesenha formas e
espaçamentos (não apenas cores): envio e ferramentas em quadrados arredondados,
menu com cartões de toque, cabeçalho/seleção de modelo e cartões de PDFs legíveis.

Ícones reais de `tabler/tabler-icons` (menu-2, edit, plus, arrow-up) são SVG
incorporados em CSS, sem CDN, npm, React ou rede. O projeto está sob MIT; cópia
da licença e atribuição em `docs/third_party/TABLER_ICONS_LICENSE.md`.
Não importar Pico CSS: projeto arquivado em 2026, estilos globais poderiam
interferir nos controlos existentes.

### Aplicação isolada sobre a versão **realmente** instalada no OPPO

O instalador completo recusa o SHA do `server.py` instalado (versão diferente
da referência autorizada). Esse bloqueio deve ser **mantido**. Não trocar o
servidor nem reconfigurar SQLite para atualizar estilos. Com a fonte em
`~/nova_stable_source` e destino `~/NOVA_V1_APP`:

```bash
cd "$HOME/nova_stable_source"
git pull --ff-only
python3 tools/apply_mono_ui.py --target "$HOME/NOVA_V1_APP"
python3 tools/apply_mono_ui.py --target "$HOME/NOVA_V1_APP" --apply
```

A primeira chamada é uma pré-visualização sem alterações; a segunda é explícita.
O aplicador só aceita a interface com marcador `NOVA STABLE UI POLISH` ou uma
versão anterior de `NOVA MONO UI V2`, exige IDs de controlos conhecidos,
faz backup de `index.html` em `.nova-ui-backups/` e troca esse HTML
atomicamente. **Toda a lógica JavaScript é preservada.** Fora do CSS, admite
exatamente seis mudanças de apresentação em HTML, com texto e elementos
previamente conhecidos (labels de ferramentas e modelo, `rows=1` e `details` dos
diagnósticos); recusa outros layouts em vez de os sobrescrever.
Não interrompe o servidor; recarregar o navegador sem cache depois de aplicar.

Gates específicos: executar `NOVA_OFFLINE=1 python3 evaluations/run_tests.py`
na fonte; verificar botões, teclado Android, menu e documentos no OPPO; confirmar
que dados, API e comportamento de conversa continuam iguais. Nenhum teste no
OPPO foi executado pelo assistente neste commit.

## NOVA COMPACT V3 — correções orientadas pelas capturas do OPPO

As imagens do OPPO mostraram quatro problemas: composer desproporcionadamente
alto quando vazio, opções de ferramentas com altura excessiva, cabeçalho
saturado e botões técnicos a competir com as opções de utilização quotidiana.

A revisão V3 corrige:

- O `textarea` começa com uma linha (`rows=1`) e usa
  `field-sizing:content` em navegadores compatíveis; o fallback permanece
  compacto, com deslocamento interno em textos longos.
- Painel das ferramentas agora é um popover ancorado acima do composer; não
  empurra toda a conversa para cima. Ferramentas em duas colunas e botões
  de diagnóstico dentro de um `<details>` fechado por defeito.
- Rótulos curtos: Pesquisa na Web, Pesquisa aprofundada, Anexar ficheiro.
  Funcionalidade/IDs/estado dos controlos não mudam.
- Cabeçalho mais baixo; logótipo reduzido (escondido no OPPO estreito),
  seletor de modelo com mais espaço e designação curta, botões compactos no composer.
- Espaçamento de mensagens e ações de feedback reduzidos, emojis do feedback
  apresentados em cinzento.

Requer validação real em OPPO para compatibilidade de teclado, font scaling,
altura do composer, movimento do scroll, menus, leitura/seleção de PDFs,
conteúdo histórico e interações com o painel. As verificações sintáticas,
unittest e Chromium do repositório não provam ergonomia no aparelho. Testar
primeiro a pré-visualização e a suite completa, sem chamadas pagas, depois
aplicar com o comando descrito acima. Não substituir `server.py`.
