# Avaliação de Free Claude Code para a NOVA — 11-11-2026

Repositório: https://github.com/Alishahryar1/free-claude-code

## Factos verificados em README/código

- É um **proxy/agregador entre clientes de programação** (Claude Code,
  Codex, Aider e outros) e vários provedores/modelos. Não fornece um modelo
  Claude gratuito nem elimina os limites dos fornecedores.
- O README anuncia 12 harnesses, 61 fornecedores e 1,3 mil milhões de tokens
  gratuitos mensais agregados. Isto é **uma afirmação promocional do projeto**,
  não quota gratuita garantida para cada utilizador.
- Contém gestão de rotas com modelo primário e fallbacks ordenados
  (`src/free_claude_code/application/routing.py`),
  classificação de falhas estável (`core/failures.py`),
  rate-limiting por janela temporal (`core/rate_limit.py`) e
  diagnóstico de disponibilidade do proxy (`cli/launchers/common.py`).
- `pyproject.toml` fixa Python **3.14.10** e inclui FastAPI, uvicorn,
  httpx, discord.py, grpcio, tiktoken, etc. O conjunto é **muito maior**
  que o runtime atual da NOVA; não há demonstração de instalação estável no
  OPPO/Termux arm64.
- Licença raiz: **AGPL-3.0-only**. Não copiar ficheiros para o
  repositório privado da NOVA sem avaliação de compatibilidade e obrigações.
  Estudar conceitos e produzir implementação independente é preferível.
- O projeto tem retries/fallback automáticos. Uma chamada paga cuja resposta
  se perdeu pode já ter consumido tokens; repetir automaticamente a mesma
  pergunta seria perigoso para orçamento, idempotência e histórico da NOVA.

## Ideias priorizadas para a NOVA

| Prioridade | Padrão observado | Decisão de implementação |
|---|---|---|
| P0 | Rate limiting | **Aplicado na candidata de limites**: cache de 90 segundos por combinação de credenciais, atualização manual, hora original preservada, sem nova inferência |
| P1 | Categorias de falhas | Classificar 401/403, 429, timeout, erro temporário e contexto excedido para apresentar instruções úteis ao utilizador e ao agente |
| P1 | Router de modelos | Registar capacidades, disponibilidade, preço, política de privacidade e limites antes da seleção do modelo |
| P2 | Fallback por modelo/provedor | Apenas quando houver erro **confirmado antes da inferência** ou aprovação explícita; nunca reenviar automaticamente um pedido de resultado incerto |
| P2 | Diagnóstico local | «Verificar ligação/configuração» por fornecedor, com GET e mocks, sem credenciais no frontend |
| Não agora | Instalar o proxy FCC completo | Não justificado por tamanho, dependências e incompatibilidades potenciais no Android |
| Não agora | Ligar Claude Code/Codex aos projetos NEXUS/FM26 | Fere isolamento estabelecido; não solicitado como exceção e não necessário para o uso pessoal |

## Segurança e aceitação

Manter a NOVA autónoma do ponto de vista da experiência, **não dar
autonomia de execução ao modelo**. Separar o que a API confirmou daquilo
que foi inferido, manter o orçamento existente e a opção do utilizador
sobre dados enviados a fornecedores gratuitos.

Esta avaliação não instala, importa ou executa o código do FCC. Apenas
inspira mecanismos originais, testados com fixtures. Não alegar que qualquer
uma das funcionalidades anunciadas pelo FCC foi demonstrada no OPPO.

Fontes verificadas no GitHub:
- https://github.com/Alishahryar1/free-claude-code/blob/main/README.md
- https://github.com/Alishahryar1/free-claude-code/blob/main/LICENSE
- https://github.com/Alishahryar1/free-claude-code/blob/main/pyproject.toml
- https://github.com/Alishahryar1/free-claude-code/blob/main/src/free_claude_code/application/routing.py
- https://github.com/Alishahryar1/free-claude-code/blob/main/src/free_claude_code/core/failures.py
- https://github.com/Alishahryar1/free-claude-code/blob/main/src/free_claude_code/core/rate_limit.py
