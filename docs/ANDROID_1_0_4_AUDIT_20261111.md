# NOVA AI Android 1.0.4 — Auditoria técnica (11/11/2026)

## Escopo e versão de referência
- Referência operacional aprovada no OPPO pelo proprietário: NOVA AI 1.0.3.
- Android independente de Termux, `applicationId=pt.novaai.oppo.stable`, `versionCode=7`.
- Alterações circunscritas ao Android e testes; `index.html` original para Termux não alterado.
- Chaves privadas continuam no Android Keystore. Sem cópia automática nem integração com NEXUS/FM26.

## Problemas localizados e reparações
1. **Bootstrapping de sessão:** anteriormente o URL temporário usava o mesmo valor secreto do cookie de sessão e podia ser reutilizado. A 1.0.4 introduz `_LAUNCH` separado e de utilização única; testes cobrem consumo, replay e reabertura.
2. **Modelo pago visível mas inutilizável:** a APK bloqueava inferência paga no backend, mas apresentava opções no menu e sugestões pagas. A 1.0.4 remove as opções pagas *apenas da cópia Android da interface*, filtra o catálogo e limita aconselhamento a modelos gratuitos. Não altera o comportamento da NOVA Termux.
3. **Backup incompleto:** exportação anterior apenas para conversa. A 1.0.4 cria snapshot SQLite consistente através de `Connection.backup` e permite guardá-lo por `ACTION_CREATE_DOCUMENT` após consentimento. O backup abrange memória, chats, documentos processados, pesquisas e uso. Não inclui chaves Keystore, nem altera a BD original. O ficheiro temporário privado é removido após o processo.
4. **Diagnóstico insuficiente:** `PRAGMA quick_check` preservado, com novas contagens de pesquisas e anexos e tamanho da base local. Nenhum diagnóstico chama OpenRouter ou revela textos privados.
5. **Orientação errada para credenciais:** após remover a barra do topo, a mensagem de chave em falta continuava a indicar o botão OpenRouter superior. Atualizada para `Menu → Definições da aplicação → Configurar OpenRouter`.

## Controlo de risco
- Modelos gratuitos podem não estar disponíveis no fornecedor em todos os instantes; sem garantia de custos de rede ou quotas.
- A cópia SQLite **não está cifrada** quando guardada fora da sandbox Android: contém dados pessoais; exige armazenamento privado. Esta versão **ainda não implementa reposição (restore)**. Não apresentar a exportação como recuperação testada.
- Não foi implementado motor local 4B: exige ensaios de RAM, bateria, desempenho e estabilidade no OPPO antes de incorporar componentes pesados.
- Nenhum código do laboratório é executado automaticamente; permanece sujeito a aprovação.
- As chaves da assinatura APK permanecem fora do código-fonte e fora do próprio APK. O certificado de assinatura deve coincidir com a versão estável original antes da instalação.

## Aceitação
1. `evaluations/run_tests.py` e `tests.test_android_integrated_v04 + tests.test_android_ui_adapter`: aprovados no GitHub Actions sem falhas antes da assinatura.
2. `gradle :app:assembleRelease`, `aapt` pacote e versão, permissões e integridade do ZIP.
3. `apksigner verify` v2/v3 e comparação SHA-256 do certificado com o da NOVA 1.0.
4. Teste no OPPO: atualizar **sem desinstalar**, reabrir, confirmar conversa e memória, chamar modelo gratuito, fazer backup por seletor Android, cancelar outro backup sem resíduos e confirmar autenticação após fechar e abrir.
5. Não concluir aprovação de uso diário antes do ensaio real no OPPO. O teste automatizado não demonstra todos os comportamentos de teclado, Android SAF e gestão de processos pelo sistema.

## Melhorias deliberadamente adiadas
- Restauração de backup só depois de ensaios atómicos de recuperação, conflito de versões, integridade, rollback e migrações.
- Modelo local GGUF apenas após benchmark real de tempo, RAM e calor no dispositivo.
- Modelos pagos continuam bloqueados; qualquer alteração futura precisa de autorização e de limites efetivos no fornecedor, não apenas de estimativa interna.
