# NOVA — corrigir fontes irrelevantes em perguntas sobre a própria aplicação

Status: correção candidata, sem instalação no OPPO nem chamadas pagas.

## Regressão observada
Pergunta sobre os pontos fortes, fracos e capacidades da NOVA originou
artigos de entrevistas de emprego. A NOVA reconheceu a irrelevância na resposta
mas deixou os oito URLs na lista de fontes. Também afirmou incorretamente que
não tem memória persistente entre sessões, apesar do histórico e das memórias
explicitamente aprovadas serem guardados em SQLite.

## Causa identificada no código
- `generate()` usava a pesquisa ativada por defeito para qualquer pergunta
  exceto uma saudação simples.
- `search_query_for_message()` devolvia termos como «pontos fortes e fracos»,
  gerando resultados relacionados com entrevistas.
- A leitura de notas históricas podia acrescentar fontes velhas se a pesquisa
  estivesse desligada.

## Correção mínima e verificável
- `is_self_capability_question()` reconhece perguntas dirigidas à NOVA sobre
  capacidades, ferramentas, limitações e pontos fortes/fracos.
- A pesquisa automática é dispensada *apenas* neste caso. Uma ordem explícita
  de pesquisa continua permitida, e perguntas sobre emprego não são filtradas.
- Não são injetadas notas de web antigas para perguntas sobre capacidades da NOVA.
- O modelo recebe informação factual sobre funcionalidades locais, limites e
  memória persistente parcial. A resposta continua a ser gerada pelo fornecedor,
  não uma garantia de completude.
- Nunca foram adicionados custos, chamadas pagas, alteração de SQLite,
  permissões ou ligações a NEXUS/FM26.

## Verificação
```bash
cd "$HOME/nova_stable_source"
NOVA_OFFLINE=1 python3 evaluations/run_tests.py
```
A suite `tests/test_self_capabilities_search.py` usa respostas fictícias e
confirma ausência de DDG, ausência de notas irrelevantes, presença do contexto
aplicacional e preservação da pesquisa explicitamente pedida.

## Gate operacional
Esta branch baseia-se diretamente no PR #4, cujo `server.py` corresponde ao código
`server.py` realmente instalado, cujo hash conhecido é
`7e3d60017b81b8f4722c049dc50f6353ed0798288a06af5df414cf3c1392c297`.
É proibido promover este `server.py` ou usar o instalador completo até verificar
o resto da instalação no OPPO, comparar diferenças e
aplicar só a correção necessária. O hash original da PR #4 coincide. Preservar `data/`, o servidor em execução e
as cópias de segurança. Não publicar segredos ou bases de dados no GitHub.

Critério de aceitação no OPPO: repetir a pergunta que falhou; não devem surgir
links de entrevistas, nem alegação absoluta de ausência de memória entre sessões.
Pesquisar explicitamente notícias externas deve continuar funcional. 
