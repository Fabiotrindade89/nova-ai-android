# NOVA Android 1.0.7 — qualidade das respostas

**Estado:** código e APK *não assinada* compilados; ainda **não** distribuir
como atualização Android até a APK ser assinada com a chave original da NOVA.

## Objetivo e âmbito

Pedido do proprietário após confirmar que a 1.0.6 responde corretamente:
reduzir respostas longas a perguntas triviais, dar prioridade a informação
principal e fontes institucionais pertinentes e evitar relatórios de proveniência
técnica na resposta por defeito.

A NOVA Termux, os modelos permitidos, os limites financeiros, os dados
privados e o formato da base SQLite não foram alterados.

## Alterações

- Regras editoriais apenas no encaminhamento gratuito do Android: pergunta
  factual simples recebe instruções de responder habitualmente em 1–2 frases,
  com mais contexto se a incerteza o exigir.
- Perguntas de análise, comparação, programação, pesquisa metodológica ou
  pedidos explícitos de detalhe preservam respostas extensas quando necessário.
- Instrução explícita para não repetir, no texto principal, contagens e
  relatórios técnicos de pesquisa. A interface já apresenta os detalhes em
  **Fontes e verificações**.
- Prioridade heurística na leitura de candidatos institucionais *apenas se
  relevantes para a pergunta e presentes na pesquisa*. Manutenção da
  diversidade de domínios; nenhum URL é inventado, removido ou consultado
  adicionalmente.
- O modelo é instruído a citar apenas materiais recebidos e não a afirmar
  verificação independente sem provas. Os critérios de domínio apenas
  priorizam fontes; **não comprovam a veracidade do conteúdo**.
- A qualidade e concisão são instruções probabilísticas, não uma garantia de
  que todo o modelo remoto as siga; por isso, requer avaliação em OPPO.

## Validação CI

- GitHub Actions: https://github.com/Fabiotrindade89/nova-ai-oppo-private/actions/runs/43186286508
- 325 testes Python executados; 19 ignorados; zero falhas.
- 24 testes Android isolados executados; todos aprovados.
- `assembleRelease`: sucesso.
- `applicationId`: `pt.novaai.oppo.stable`.
- `versionCode`: 10; `versionName`: 1.0.7.
- Artefacto `nova-android-1.0.7-monochrome-unsigned` é **não assinado e
  não instalável como atualização**.
- Sem credenciais, keystore ou dados privados embutidos no pacote.
- O código do servidor Termux foi mantido byte a byte.
- A assinatura **não foi concluída** nesta revisão e o certificado da APK
  final ainda **não** foi verificado.

## Aceitação no OPPO após assinatura com a chave original

1. Instalar a APK assinada por cima da 1.0.6, **sem desinstalar**.
2. Confirmar que memória, histórico e chaves do Keystore continuam acessíveis.
3. «Quem é o rei de Espanha?» → resposta curta, nome e reinado; sem nota de
   8 resultados, 4 páginas, etc.
4. «Explica detalhadamente as funções constitucionais e apresenta fontes»
   → resposta mais completa, com referências apoiadas nos resultados.
5. «☰ → Definições da aplicação → Verificar a NOVA» → integridade da BD OK.
6. Com e sem pesquisa, verificar que a NOVA não inventa fontes oficiais nem
   oculta falhas materiais de verificação.

## Segurança da assinatura

A distribuição depende da **chave original de assinatura privada** do
proprietário. Nunca colocar ficheiros `.p12`, passwords nem JSON de chaves
API num commit, em artefactos públicos ou em conversas de chat. Não usar
uma keystore regenerada: quebraria a atualização e exigiria desinstalação.
