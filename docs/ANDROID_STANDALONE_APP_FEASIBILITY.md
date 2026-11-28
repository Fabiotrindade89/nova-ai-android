# NOVA — opção futura de APK privado, sem Termux

Nota de viabilidade (11-11-2026). **Não é uma implementação de APK**:
a NOVA V4.x operacional continua a correr no OPPO via Termux até uma
substituição explicitamente validada.

## Objetivo do proprietário

- Uma aplicação Android instalável diretamente por APK, com ícone,
  ecrã de chat e menus próprios, persistência de memória/dados e sem
  precisar de abrir Termux.
- Uso pessoal, independente de NEXUS/FM26; orçamento existente
  OpenRouter/Tavily e sem nova assinatura obrigatória.
- Desenvolver e operar sem computador pessoal. A compilação Android
  pode ser feita pelo GitHub Actions, respeitando os limites da conta.
  Não exigir Android Studio num PC local.

## Custos a distinguir

| Item | Situação |
|---|---|
| APK privado instalado por sideload | Sem taxa de publicação |
| Gradle/Android SDK + Chaquopy 17.x | Ferramentas gratuitas/open source |
| GitHub Actions | Minutos gratuitos sujeitos ao plano e limites |
| Publicação Google Play | 25 USD, registo único da Play Console |
| Servidor cloud | Não necessário se backend corre na própria app |
| OpenRouter | Mantém custo/limites reais dos modelos escolhidos |
| Tavily | Plano Researcher gratuito: 1.000 créditos por mês; PAYG OFF |

Fontes:
- https://support.google.com/googleplay/android-developer/answer/6112435
- https://support.google.com/googleplay/android-developer/answer/14151465
- https://chaquo.com/chaquopy/license/
- https://chaquo.com/chaquopy/doc/current/versions.html
- https://github.com/pricing
- https://www.tavily.com/pricing

## Arquitetura candidata para estudar

1. **WebView Android** para reaproveitar a interface atual e manter
   identidade visual e acessibilidade. A navegação não deve depender
   de serviços publicamente expostos.
2. **Backend Python embebido** via Chaquopy, com adaptação gradual:
   caminhos dos ficheiros e de SQLite, inicialização, serviços,
   requisições de rede, callbacks de escolha de ficheiros e download,
   permissões e limites de execução em background.
3. A alternativa mais robusta poderá ser uma ponte nativa
   Kotlin/Java↔Python em vez de replicar um servidor HTTP
   permanente. Exige protótipo e validação funcional.
4. **Migração de dados explícita**: conservar original no Termux,
   exportar/importar por canal intencional e seguro, verificar
   integridade e hash antes de qualquer substituição. Apps Android
   não têm acesso automático ao diretório privado de Termux.
5. **Signing APK e versões**: guardar a chave de assinatura em
   armazenamento seguro; não a publicar no GitHub. Nunca embutir as
   chaves Tavily/OpenRouter no APK distribuível. Cada instalação
   pessoal configura segredos em armazenamento privado.
6. **Teste de longa duração**: Android pode suspender tarefas de
   fundo. A experiência precisa de um fluxo previsível quando a
   aplicação é fechada, reaberta ou o sistema reclama memória.

## Gating sem promessas prematuras

- Primeiro fechar QA da V4.x e fotografias/testes reais no OPPO.
- Fazer protótipo Android **sem tocar na instalação de Termux**,
  com dados e chaves fictícios; gerar APK assinado de teste.
- Executar no OPPO: chat sem chamada paga, SQLite, ficheiros,
  memória, pesquisa limitada, orçamento e retorno de background.
- Só depois pedir autorização explícita para importar dados,
  configurar chaves reais e considerar desativar a versão Termux.

Criar um APK sozinho **não faz com que a inferência da OpenRouter
ou a pesquisa Tavily se tornem serviços locais**. Se um dia a
aplicação for distribuída a outras pessoas, não embutir chaves
pessoais nela e reavaliar um backend próprio e respetivos custos.
