# NOVA Android 1.0.0-rc1 — plano de validação no OPPO

**Estado:** candidato de lançamento, ainda não APK final de distribuição.
**Base:** NOVA integrada V0.4, motor V4.4 no mesmo commit.
**Aplicação Android:** `pt.novaai.oppo` (nova sandbox; não substitui a beta
`pt.novaai.oppo.integratedbeta` nem a versão Termux).
**Distribuição atual:** APK **debug** produzida por GitHub Actions, não assinada
com chave de lançamento estável. O SHA256SUMS.txt acompanha a APK.

## O que foi alterado em relação à beta

1. Corrigida dependência frágil de `HOME` do Chaquopy: o diretório privado é
   explicitamente o `getFilesDir()` fornecido pelo anfitrião Android.
2. Adicionado botão **Verificar** com diagnóstico *offline* da sessão local,
   SQLite `PRAGMA quick_check`, número de mensagens e de memórias (sem conteúdo).
3. Limpado o histórico de navegação do WebView depois do login local para
   não conservar o URL de bootstrap com o token.
4. Identificador final da aplicação independente dos protótipos anteriores,
   nome visível **NOVA AI**, versão RC1.
5. Compatibilizados testes antigos V0.2/V0.3 com o teste da arquitetura integrada,
   sem substituir os seus contratos originais.
6. Workflow CI exclusivo da RC1, com revisão offline, permissão INTERNET única,
   verificação do package/version, inspeção do APK e SHA-256.

## Procedimento de aceitação no OPPO

- [ ] Descarregar `nova-android-rc1-debug` do workflow "NOVA Android RC1 APK"
      em `release/nova-android-rc1-20261111`, extrair `app-debug.apk`;
      comparar SHA-256 com `SHA256SUMS.txt`. Não instalar artefactos de
      workflows com falha.
- [ ] Abrir sem Termux; confirmar o nome **NOVA AI**.
- [ ] Premir **Verificar**. Esperado: `server_started=true`,
      `loopback_only=true`, `database_integrity=ok`,
      `paid_models_blocked=true`.
- [ ] Criar conversa e memória de teste sem dados pessoais. Fechar completamente
      a aplicação e reabrir; no diagnóstico, os contadores não devem diminuir.
- [ ] Com chave OpenRouter gratuita configurada em menu nativo e
      `Gratuito · automático`, enviar uma pergunta pública. A resposta deve
      aparecer no chat e persistir após reabrir. As quotas do fornecedor
      podem impedir resposta; não assumir que gratuito implica ilimitado.
- [ ] Configurar Tavily opcionalmente e verificar pesquisa/fonte.
      Consultas podem consumir créditos gratuitos.
- [ ] Importar um TXT simples e um PDF de texto digital; verificar excertos.
      PDF digital apenas, OCR indisponível.
- [ ] Usar **Exportar** e abrir o JSON guardado na pasta escolhida;
      não partilhar exportações privadas.
- [ ] Verificar suspensão/retoma da app, teclado, rotação, tamanho da UI,
      seleção nativa de ficheiros e links externos.

## Segurança e limites

- Não são importadas chaves, conversas, notas ou ficheiros de outras APKs nem
  da NOVA Termux; as credenciais devem ser introduzidas na própria app.
- O botão Exportar guarda apenas histórico de conversas, **não** memórias,
  anexos nem chaves; não é uma ferramenta de migração completa.
- Modelos pagos e aprendizagem automática mantêm-se bloqueados.
- Não existem permissões para contactos, câmara, localização ou
  armazenamento externo geral.
- A aplicação usa OpenRouter para inferência; não é um modelo LLM offline.
- Esta build debug não permite garantir atualizações futuras preservando
  dados sem uma chave de assinatura estável. Não desinstalar versões com
  dados importantes antes de criar um plano de exportação/migração.

## Portões para `1.0.0` final

1. CI completa em commit imutável, APK/manifest verificados e SHA registado.
2. Aceitação real no OPPO: arranque, memória persistente, chat gratuito,
   upload, pesquisa opcional, exportação e retoma.
3. Chave de assinatura de lançamento estável sob controlo do proprietário,
   fora do repositório e de logs. Gerar release APK e verificar assinatura.
4. Estratégia explícita para retenção/importação de dados existentes.
5. Sem falsos positivos: RC1 debug não recebe o rótulo de APK final.
