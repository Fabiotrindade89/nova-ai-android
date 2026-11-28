# NOTICE / Avisos de licenciamento

NOVA AI — Copyright (C) 2026 Fabiotrindade89.

Este programa é software livre: pode redistribuí-lo e/ou modificá-lo nos termos
da GNU General Public License, versão 3, publicada pela Free Software Foundation
(ver `LICENSE`). É distribuído SEM QUALQUER GARANTIA.

## Componentes de terceiros (não incluídos neste repositório, salvo indicação)

| Componente | Licença | Utilização | Incluído aqui? |
|---|---|---|---|
| llama.cpp / ggml (ggml-org), revisão `9048bad8d6e3a0f9f1726e238e451181c7e02613` | MIT | motor GGUF nativo; obtido no build em `android-prototype/vendor/llama.cpp` | Não |
| Chaquopy 17.2.0 (plugin Gradle) | MIT | Python embutido na APK | Não |
| pypdf 6.21.4 | BSD-3-Clause | leitura de PDF na APK | Não |
| ddgs | MIT | pesquisa web opcional (Termux) | Não |
| reportlab | BSD-3-Clause | apenas testes | Não |
| Pillow | MIT-CMU (HPND) | apenas `tools/generate_nova_launcher_icon.py` | Não |
| Tabler Icons (Paweł Kuna) | MIT | 4 ícones SVG embutidos em `index.html` | Sim — texto da licença em `docs/third_party/TABLER_ICONS_LICENSE.md` |
| CPython, OpenSSL, SQLite (runtime Chaquopy) | PSF / Apache-2.0 / domínio público | só em APKs compiladas | Não |

Todas as licenças acima são permissivas e compatíveis com a GPL v3. Quem
distribuir APKs compiladas deve reproduzir os avisos de copyright e licença
destes componentes (em particular MIT de llama.cpp, Chaquopy, ddgs, Tabler Icons).

## Não incluído / Not included

Modelos GGUF ou pesos de qualquer modelo (cada um tem licença própria, a
verificar pelo utilizador), chaves de API, chaves de assinatura, APKs,
bases de dados, cópias de segurança e registos. NOVA AI é independente e não é
produto oficial de nenhum fornecedor de modelos.
