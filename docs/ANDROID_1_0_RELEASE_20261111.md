# NOVA AI Android 1.0.0 — lançamento independente

## Âmbito
- APK Android ARM64 independente de Termux. Pacote: `pt.novaai.oppo.stable`.
- Mantém as RC1/RC2 e a instalação Termux intactas. Não migra automaticamente conversas, memória ou dados entre sandboxes Android.
- Motor Python NOVA e interface atual incorporados na APK; armazenamento SQLite privado e chaves cifradas pelo Android Keystore.
- Pesquisa online depende da rede; geração de respostas depende da OpenRouter configurada pelo proprietário. Apenas modelos gratuitos são autorizados nesta versão.
- Aprendizagem periódica Android desativada: investigação apenas mediante ação explícita.
- Não integra, importa nem acede automaticamente aos projetos NEXUS ou FM26.

## Migração autorizada de chaves do Termux
1. No Termux, executar `python3 tools/exportar_chaves_nova_termux.py` a partir de uma cópia do script obtido deste repositório privado.
2. Se forem encontradas várias pastas NOVA, usar `--data-dir <caminho-da-NOVA>/data`.
3. O script cria `NOVA_IMPORTAR_CHAVES_APAGAR_....json` na pasta Downloads do telemóvel. Contém chaves em texto legível e **não pode ser publicado nem enviado a terceiros**.
4. Abrir a NOVA final > **Importar chaves** > escolher o ficheiro na pasta Downloads. O Android armazena as chaves no seu Keystore; o ficheiro de origem não é gravado na sandbox da app.
5. Voltar ao Termux e apagar `~/storage/downloads/NOVA_IMPORTAR_CHAVES_APAGAR_*.json` **apenas depois de confirmar a importação**. Nunca enviar o JSON para o ChatGPT/GitHub.
6. Em alternativa, preencher OpenRouter e Tavily pelos botões nativos. A app não tem permissões para ler ficheiros privados de outras apps sem interação do utilizador.

## Assinatura e atualizações futuras
- O workflow de lançamento gera uma chave privada de assinatura específica desta APK, produz uma release assinada v2/v3 e um ZIP de cópia de segurança separado contendo **a chave e a palavra-passe**.
- Esta primeira emissão só é tratada como atualizável depois de o proprietário descarregar e guardar esse ZIP num local privado e duradouro. Nunca o publicar, nem o incluir no repositório ou na APK.
- Não executar novamente o workflow de bootstrap para distribuir uma atualização: isso geraria outra chave, incompatível com as atualizações. Para versões posteriores, assinar com **a mesma** chave guardada.
- A assinatura e o pacote `pt.novaai.oppo.stable` são novos. O Android não atualiza por cima da RC1; instala lado a lado.

## Verificações automatizadas
- Regressão offline completa + testes específicos.
- Compilação release, zipalign, assinatura via apksigner, verificação de pacote e v2.
- Inspeção de permissões e de conteúdos do APK para impedir inclusão de chaves ou bases de dados do proprietário.
- SHA-256 e certificado da release publicados no log de compilação.

## Critérios de aceitação pendentes no OPPO
1. Instalação e arranque sem Termux e sem erros de WebView.
2. Diagnóstico com `database_integrity=ok`; conservação de histórico e memória após fechar e reabrir.
3. Migração real de chave OpenRouter/Tavily e funcionamento de um pedido num modelo `:free`.
4. Exportação para destino Android pelo botão nativo, importação de TXT/PDF e investigação manual.
5. Conservação de credenciais após reabrir; atualização futura só com certificado permanente guardado.

A compilação/assinatura automática **não prova** estes testes físicos. Não publicar numa loja nem prometer funcionamento integral antes deles.
