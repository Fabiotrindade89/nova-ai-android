# NOVA AI Android — Auditoria técnica e alterações da v1.0.4

**Base:** versão 1.0.3 monocromática testada no OPPO pelo proprietário.
**Âmbito:** código Android, interface WebView, Python local, armazenamento SQLite,
credenciais, pesquisa, modelos, ficheiros, aprendizagem, laboratório e pipeline de release.
**Compromisso:** preservar o package `pt.novaai.oppo.stable`, o certificado da 1.0,
o SQLite e o Android Keystore. Nenhuma migração destrutiva.

## Resultados corrigidos

| Área | Problema da v1.0.3 | Alteração na v1.0.4 | Prova |
|---|---|---|---|
| Cópia de segurança | Exportação só das conversas; memórias, notas, ficheiros extraídos e qualidade ficavam fora | Menu nativo **Guardar cópia dos dados (sem chaves)**; snapshot SQLite consistente com WAL e `PRAGMA quick_check`; destino escolhido pelo utilizador via SAF; ficheiro temporário privado apagado em sucesso/cancelamento | Teste SQLite snapshot vs. escrita posterior; teste Java para seletor e limpeza |
| Interface de modelos | Mostrava seleções e critérios pagos que o Android rejeitava | Adaptação do HTML **só da APK** para mostrar três modelos gratuitos; aconselhamento do servidor filtrado para alternativas gratuitas | Regressão DOM/UI e teste de aconselhamento com stub sem rede |
| Autenticação | O URL de arranque continha a própria chave da sessão e podia ser reutilizado | Chaves separadas: código de bootstrap aleatório de **utilização única** e cookie de sessão independente; novo bootstrap em cada reabertura da Activity | Replay URL devolve 403; novo código consegue autenticar |
| Diagnósticos | Apenas estado geral da BD, chat e memória | Acrescentados contadores de artigos e ficheiros, tamanho da BD e disponibilidade da exportação; sem texto privado nem tokens | Testes offline de integridade e ausência de conteúdo privado |
| Arranque repetido | Instrumentação poderia envolver funções de modelo repetidamente após Activity recriada | Instalação idempotente das proteções de modelos pagos e da lista gratuita | Regressão de dupla instalação |

## Verificações que já existiam e permanecem
- APK ARM64 independente do Termux.
- API HTTP vinculada a `127.0.0.1`, cookie `HttpOnly` e isolamento de origem.
- Credenciais OpenRouter e Tavily cifradas no Android Keystore; nenhuma chave no APK.
- Modelos pagos bloqueados pela execução, além de ocultados na interface.
- Ficheiros selecionados explicitamente, com limites de dimensão e tratamento de dados não confiáveis; sem execução de código analisado.
- Sem permissões para câmara, contactos, localização ou acesso geral ao armazenamento.
- Sem integração com NEXUS/FM26 e sem operações financeiras/trading.
- Estilo monocromático original, botão + e seta sem duplicação.

## Riscos, limites e trabalho que **não** foi implementado
1. **A cópia de dados exportada não é cifrada**; pode incluir informação sensível em memórias, conversas e documentos analisados. Guardar apenas em destino privado. As chaves das APIs ficam no Keystore e não estão incluídas.
2. A v1.0.4 **exporta** uma cópia SQLite, mas **não oferece recuperação automática** dessa cópia. Uma futura função de restauro exigiria pré-visualização, validação de versão e rollback, para não destruir a base do utilizador.
3. Os modelos gratuitos e os fornecedores externos podem impor quotas, indisponibilidades, políticas de retenção e filtros. Não existe garantia de respostas totalmente sem restrições.
4. **Nenhum modelo LLM é executado localmente** na v1.0.4. Adicionar Qwen 4B requer medição real de RAM, armazenamento, velocidade e qualidade no OPPO antes de integrar.
5. Regressões offline e compilação não substituem teste em dispositivo: verificar exportação SAF, arranque após reiniciar, resposta gratuita, histórico, menu e utilização prolongada.
6. SQLite permanece em armazenamento privado da app mas sem SQLCipher. Evita-se migração de formato/encriptação sem plano de recuperação e teste em OPPO.
7. O pipeline de assinatura usa o certificado v1.0 gerado anteriormente. O proprietário deve conservar a chave de assinatura permanente em segurança.

## Protocolo de aceitação no OPPO
1. Atualizar a partir da 1.0.3 **sem desinstalar**.
2. Confirmar chat, memórias e `openrouter_configured: true` após fechar/reabrir.
3. Selecionar **☰ → Definições da aplicação → Verificar a NOVA**: `database_integrity=ok`.
4. Selecionar **Guardar cópia dos dados (sem chaves)**, escolher destino e verificar que o ficheiro `.sqlite3` existe.
5. Confirmar dropdown só com modelos gratuitos, uso de pesquisa, ficheiros, laboratório estático e botão de enviar.
6. Em caso de falha, não apagar a instalação; preservar dados e reportar captura/erro sem credenciais.

## Critérios da entrega
Workflow assina **a mesma identidade** e compara o certificado SHA-256 com a 1.0.
Permissões, estrutura do APK e SHA-256 verificados. O GitHub Actions disponibiliza
o artefacto assinado para download sem depender do sistema de ficheiros do ChatGPT.
