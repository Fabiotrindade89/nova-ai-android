#!/usr/bin/env python3
"""Apply only NOVA monochrome CSS to an installed instance.

Only a short allowlist of visual HTML labels/layout and CSS is modified.\nNo Python, JavaScript, database, configuration or secret is modified.
Default operation is preview. Applying is explicit and leaves a local backup.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / "index.html"
OLD_MARK = "/* NOVA STABLE UI POLISH"
NEW_MARK = "/* NOVA MONO UI V2"
COMPACT_MARK = "/* NOVA COMPACT V3"

# Only these six, UI-only DOM adjustments are allowed. Values and API IDs stay unchanged.
UI_UPGRADES = (
    ('rows="3" placeholder="Pergunta o que quiseres…"',
     'rows="1" placeholder="Pergunta o que quiseres…"'),
    ('<option value="rapido" selected>DeepSeek V4.1 Flash</option>',
     '<option value="rapido" selected>DeepSeek Flash</option>'),
    ('> Pesquisa DuckDuckGo (ligada por defeito)</label>',
     '> Pesquisa na Web</label>'),
    ('> Investigar a fundo (2 pesquisas · 4 páginas)</label>',
     '> Pesquisa aprofundada</label>'),
    ('id="fileQuick" type="button" class="tool-item">＋ Escolher ficheiro</button>',
     'id="fileQuick" type="button" class="tool-item">Anexar ficheiro</button>'),
    ('<div class="tool-buttons"><button id="searchTest" type="button">Testar pesquisa</button>'
     '<button id="readTest" type="button">Testar leitura</button>'
     '<button id="qualityTest" type="button">Autoteste de consistência</button></div>',
     '<details class="tool-tests"><summary>Diagnósticos</summary>'
     '<div class="tool-buttons"><button id="searchTest" type="button">Testar pesquisa</button>'
     '<button id="readTest" type="button">Testar leitura</button>'
     '<button id="qualityTest" type="button">Autoteste de consistência</button></div></details>'),
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def stylesheet_end(html):
    if html.count("<style>") != 1 or html.count("</style>") != 1:
        raise ValueError("Stylesheet inesperada; atualização recusada")
    return html.index("</style>")


def create_candidate(installed, source):
    if (source.count(NEW_MARK) != 1 or source.count("Tabler Icons SVG masks") != 1
            or source.count(COMPACT_MARK) != 1):
        raise ValueError("Tema monocromático compacto ou ícones ausentes na origem")
    for before, after in UI_UPGRADES:
        if source.count(after) != 1:
            raise ValueError("Origem não contém os controlos visuais esperados")
    source_end = stylesheet_end(source)
    start_source = source.index(NEW_MARK)
    if start_source > source_end:
        raise ValueError("Marcador de tema fora do CSS")
    new_css = source[start_source:source_end].rstrip()
    if any(x in new_css.lower() for x in ("<script", "</style>", "@import", "https://")):
        raise ValueError("CSS inesperado na origem")
    if new_css.count("{") != new_css.count("}"):
        raise ValueError("CSS incompleto na origem")
    old_end = stylesheet_end(installed)
    markers = (installed.count(OLD_MARK), installed.count(NEW_MARK))
    if markers not in ((1, 0), (0, 1)):
        raise ValueError("Tema instalado desconhecido; não será sobrescrito")
    old_start = installed.index(OLD_MARK if markers[0] else NEW_MARK)
    if old_start > old_end:
        raise ValueError("Marcador instalado fora do CSS")
    controls = ('id="openNav"', 'id="clearBtn"', 'id="toolsToggle"',
                'id="send"', 'id="filesList"', 'id="question"')
    if any(installed.count(name) != 1 for name in controls):
        raise ValueError("Controlos da interface não reconhecidos")
    result = installed[:old_start] + new_css + "\n" + installed[old_end:]
    # Apply only known, explicit replacements to the view. Reject drift rather
    # than guess how to merge an unknown version of HTML or script.
    expected_tail = installed[old_end:]
    for before, after in UI_UPGRADES:
        if expected_tail.count(after) == 1:
            # The diagnostics upgrade deliberately wraps the old button group,
            # so the old fragment may remain nested inside the new one.
            if before not in after and expected_tail.count(before):
                raise ValueError("HTML da instalação tem controlos duplicados")
            continue
        if expected_tail.count(before) != 1:
            raise ValueError("HTML da instalação divergiu; atualização recusada")
        expected_tail = expected_tail.replace(before, after, 1)
    result = result[:result.index("</style>")] + expected_tail
    if result[result.index("</style>"):] != expected_tail:
        raise ValueError("Mudança fora da lista autorizada")
    # Existing JavaScript logic must remain byte-identical to the installed one.
    if result[result.index("<script>"):] != installed[installed.index("<script>"):]:
        raise ValueError("O JavaScript seria alterado; operação recusada")
    return result


def safe_target(folder):
    folder = Path(folder).expanduser().absolute()
    target = folder / "index.html"
    if any(p.is_symlink() for p in (folder, target)):
        raise ValueError("Symlink não permitido")
    if folder.resolve() == SOURCE.parent.resolve():
        raise ValueError("Não alterar a pasta fonte")
    if not target.is_file() or not stat.S_ISREG(target.stat().st_mode):
        raise ValueError("index.html instalado não encontrado")
    return target


def apply(target, original_bytes, revised_bytes):
    folder = target.parent / ".nova-ui-backups"
    if folder.is_symlink():
        raise ValueError("Backup simbólico recusado")
    folder.mkdir(mode=0o700, exist_ok=True)
    if not folder.is_dir():
        raise ValueError("Caminho de backup inválido")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = folder / ("index-" + stamp + "-" + sha256(original_bytes)[:12] + ".html")
    with backup.open("xb") as f:
        f.write(original_bytes)
        f.flush()
        os.fsync(f.fileno())
    backup.chmod(0o600)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=target.parent, prefix=".nova-mono-",
                                         delete=False) as f:
            tmp = Path(f.name)
            f.write(revised_bytes)
            f.flush()
            os.fsync(f.fileno())
        tmp.chmod(target.stat().st_mode & 0o777)
        if target.read_bytes() != original_bytes:
            raise ValueError("A interface mudou durante o processo; não aplicada")
        os.replace(tmp, target)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        target = safe_target(args.target)
        source_text = SOURCE.read_text(encoding="utf-8")
        old_bytes = target.read_bytes()
        updated = create_candidate(old_bytes.decode("utf-8"), source_text).encode("utf-8")
        print("NOVA — interface monocromática")
        print("Origem:", SOURCE)
        print("Destino:", target)
        print("Anterior:", sha256(old_bytes))
        print("Candidata:", sha256(updated))
        print("Servidor, JavaScript e dados: não alterados; seis ajustes DOM controlados")
        if updated == old_bytes:
            print("RESULTADO: JÁ ATUALIZADA")
        elif args.apply:
            backup = apply(target, old_bytes, updated)
            print("Backup:", backup)
            print("RESULTADO: APLICADA; recarrega a página sem cache")
        else:
            print("RESULTADO: PRÉ-VISUALIZAÇÃO, SEM ALTERAÇÕES")
        return 0
    except (ValueError, OSError, UnicodeError) as e:
        print("RECUSADO:", str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
