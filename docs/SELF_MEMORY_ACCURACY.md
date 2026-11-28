# NOVA — memória persistente, contexto e autodescrição

Estado: candidata, não instalada automaticamente. Incidente observado no OPPO
depois de corrigida a pesquisa irrelevante. O modelo continuou a dizer
"não tenho memória persistente entre conversas" e a propor memória persistente
como nova funcionalidade.

## Fonte objetiva no código
- `history(max_items=12)` consulta a tabela SQLite `chat`; recupera até
  12 mensagens recentes com limite de 8.000 caracteres por mensagem.
- `memories()` consulta as últimas 40 entradas da tabela SQLite `memories`,
  das quais são selecionadas no máximo sete memórias relevantes para a pergunta.
- `knowledge` contém notas e resultados de pesquisa guardados localmente.
- Nem a persistência do armazenamento nem a recuperação parcial implicam
  treino dos pesos ou memória própria do fornecedor remoto.
- O histórico armazenado permanece intacto até eliminação por ação própria
  ou outro procedimento autorizado; não é reescrito para "corrigir" o modelo.

## Causa provável e mitigação
`generate()` inseria o contexto de capacidades antes do `history()`.
Autodescrições anteriores do próprio modelo podiam contradizer o estado
real e influenciar novas respostas, apesar do contexto de sistema.

Para pedidos claramente autorreferentes sobre capacidades:
1. Filtrar **apenas do contexto enviado ao modelo** respostas anteriores
   do assistente que neguem a memória persistente; não editar SQLite.
2. Repetir factos objetivos do runtime numa nova mensagem de sistema, após
   o histórico e imediatamente antes da pergunta atual.
3. Distinguir explicitamente persistência local, contexto recente e memória
   própria do modelo; não oferecer como upgrade uma funcionalidade já existente.

A filtragem de histórico não se aplica a outras conversas. A pesquisa explícita
continua a funcionar. Nada foi alterado em modelos, custos, SQLite, UI, NEXUS,
FM26, envios de documentos ou acessos a fornecedores.

## CI e validação operacional
- `tests/test_self_capabilities_search.py`: confirma ordem da informação,
  proteção do histórico SQLite, pesquisa desativada para auto-descrição e
  preservação de conversas normais.
- `tools/apply_self_routing.py`: exige hash exato do candidato, reconhece
  dois estados anteriores autorizados (servidor PR4 original e revisão de
  pesquisa/UI V3), faz backup local, exige serviço parado e aceita rollback
  apenas para o backup com hash autorizado.
- Não fazer `termux_installer.py --apply` nesta atualização. Usar somente
  patch de `server.py` após testes offline e autorização do utilizador.
- Sem teste de respostas reais em fornecedores: testes com mocks confirmam
  a composição do pedido, não garantem o comportamento do modelo em todos os
  turnos. Critério de aceitação no OPPO: pergunta sobre capacidades, pergunta
  sobre memória, e pergunta explícita de pesquisa, sem fontes inventadas.

A versão candidata destina-se exclusivamente à aplicação NOVA em
`~/NOVA_V1_APP`, porta `18767`, sem atualização de outras pastas.
