# NOVA Android — versão integrada beta v0.4

**Uma APK para testar o conjunto de funcionalidades já existente na NOVA V4.4.**
Não substitui a instalação Termux, nem importa automaticamente dados ou chaves.
É uma aplicação experimental com identificador `pt.novaai.oppo.integratedbeta`.

## Funcionalidades incluídas na mesma APK

O build inclui, a partir do mesmo commit GitHub, o `server.py`, os nove
módulos `nova_*.py` e `index.html` da NOVA operacional:

- Interface NOVA completa, conversas e histórico em SQLite Android
- Memória persistente e gestão manual de notas e propostas
- Pesquisa Tavily (quando configurada) e pesquisa DuckDuckGo como alternativa
- Modelos gratuitos da OpenRouter e gestor de modelos de 8 opções
- Painel de limites Tavily/OpenRouter, classificação de falhas, fontes e qualidade
- Uploads de texto/código e documentos PDF digitais via seletor Android
- PDF: `pypdf==6.21.4`, **sem OCR**. Não necessita de `pdftotext` do Termux
- Laboratório de código, revisão/auditoria estática de ficheiros aprovados
- Aprendizagem e pesquisa iniciadas manualmente
- Exportação de histórico por botão **Exportar** da barra Android,
  usando o seletor nativo e sem enviar o ficheiro a um serviço externo

**Limitações intencionais da beta:** modelos pagos bloqueados no backend,
mesmo que apareçam no catálogo; aprendizagem automática em background
desativada; verificação de sintaxe JavaScript por Node indisponível
(não fingir que foi executada); resultados da web dependem da ligação e
dos fornecedores. O motor é remoto: sem OpenRouter não existem respostas
geradas por modelo. Os botões não devem ser confundidos com autorização
para operar outros projetos locais. Esta APK **não tem** acesso a NEXUS/FM26.

## Segurança e dados

- SQLite, memória, uploads, laboratório, histórico e pesquisas guardados
  exclusivamente em `getFilesDir()/nova_data`, pasta privada desta APK;
  nenhum acesso aos dados privados do Termux ou das APKs v0.1–v0.3.
- API keys inseridas nos botões **OpenRouter** e **Tavily**. São cifradas
  com AES-GCM e chave do Android Keystore antes de guardar em
  `SharedPreferences` privada; apenas desencriptadas para memória durante
  o arranque. Nunca embutidas na APK nem guardadas em ficheiro Python.
- UI WebView isolada: sem `addJavascriptInterface`; origens remotas
  bloqueadas dentro do WebView. Navegação para sites externos usa o
  navegador Android.
- O servidor Python é iniciado em `127.0.0.1` numa porta aleatória.
  Exige um cookie de sessão `HttpOnly; SameSite=Strict` obtido através
  de um token de alta entropia que não é registado em logs.
  O endereço de login só é entregue pelo processo nativo.
- Apenas `android.permission.INTERNET`; nenhum acesso a localização,
  contactos, câmara ou armazenamento externo geral. File chooser e
  exportação por Android Storage Access Framework sob ação explícita.
- A beta impede o envio de **modelos pagos** para a OpenRouter.
  Utiliza apenas os modelos `:free` ou o roteador `openrouter/free`.
  Grátis não significa sem quota ou sem política de retenção.
- `android:allowBackup=false`, sem chaves ou dados importados do Termux.
- O servidor só corre enquanto o processo Android estiver vivo; não
  promete notificações, pesquisa ou aprendizagem em segundo plano.

## Instalação de teste

1. Confirmar CI da branch `prototype/nova-android-integrated-beta-v04`.
   APK debug e SHA-256 têm de estar publicados em execução `success`.
2. Descarregar o artefacto `nova-android-integrated-beta-v04-debug`,
   extrair `app-debug.apk` e instalar como **aplicação diferente**.
   Não eliminar a NOVA Termux ou as APKs antigas.
3. Abrir a APK. A interface deve surgir sem navegador/Termux.
4. **Sem chaves**, testar menus, histórico, memória local, classificação,
   ferramentas locais, laboratório, limites sem credenciais e exportação.
5. Configurar uma chave OpenRouter **no botão nativo OpenRouter**.
   Nunca partilhar a chave ou uma captura com a chave visível.
6. Selecionar no menu NOVA o modelo `Gratuito · automático`.
   Pergunta pública de teste: «Quanto é 2 + 2?». Esperar resposta,
   verificar que surge no histórico e que persiste após reabrir.
7. Configurar chave Tavily no botão nativo Tavily se quiser testar
   pesquisa. É uma consulta real que pode consumir **créditos gratuitos**.
   Não enviar dados sensíveis aos fornecedores sem rever as políticas.
8. Selecionar um TXT pequeno e PDF de texto pela área **Ficheiros**.
   Verificar importação e excertos; não usar documentos privados no
   primeiro teste. PDF digital, sem OCR.
9. Em **Limites e consumo**, verificar se fornecedores comunicam quotas,
   sem tratar `null` como saldo ilimitado.
10. Testar memória, laboratório de código sem execução, e exportação
    pelo botão nativo Exportar para um destino escolhido no Android.
11. Fechar e reabrir: verificar que histórico e memória persistem.
    Confirmar que o Termux e as versões antigas ficaram intactos.

**Não garantido até testar no OPPO:** autenticação do cookie WebView no
dispositivo, seleção nativa de ficheiros, compatibilidade de PDFs reais,
foco/teclado, comunicação com OpenRouter/Tavily e retenção após suspensão
pelo Android. Compilar em CI não demonstra estas condições.

## Problemas conhecidos que não devem ser escondidos

- Os modelos pagos são **visíveis mas recusados** por segurança nesta
  beta. Continua a ser possível utilizá-los na NOVA Termux, sujeita às
  proteções financeiras configuradas no fornecedor.
- O catálogo de preços não garante disponibilidade nem custos finais.
- Pesquisa gratuita e Tavily dependem de quotas e disponibilidade.
- Na versão integrada o leitor PDF é `pypdf` e pode produzir texto
  com formatação diferente do Poppler.
- Algumas ações do laboratório relacionadas com Node.js reportam
  «não verificado» em vez de executar ferramentas externas inexistentes.
- O botão «Exportar conversa» dentro da página pode depender do suporte
  a downloads `blob:` do WebView. Preferir o botão nativo **Exportar**.
- Esta APK usa assinatura debug de CI, não assinatura de distribuição.
  Não instalar como atualização de uma aplicação comercial.
- Nunca introduzir chaves reais numa APK cuja origem e SHA-256 não
  tenham sido verificados, nem em mensagens do ChatGPT.

## Próxima decisão

Conservar esta APK e a NOVA Termux separadas até concluir testes reais
no OPPO. Migrar dados e permitir modelos pagos exigem operação futura
autorizada, com exportação segura, confirmação de limites e rollback.
