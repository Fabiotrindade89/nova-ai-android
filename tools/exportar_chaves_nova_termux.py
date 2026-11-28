#!/usr/bin/env python3
"""Export NOVA-only provider credentials for explicit Android SAF import.

Run INSIDE Termux on the same OPPO. Does not contact any network endpoint,
does not read Nexus/FM26, and never prints an API key.
The JSON in Downloads is temporary plaintext: DELETE AFTER IMPORT.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys


def find_nova_data(home: Path) -> Path:
    matches = []
    for candidate in home.iterdir():
        if not candidate.is_dir() or candidate.is_symlink():
            continue
        name = candidate.name.lower()
        if "nova" not in name or any(tag in name for tag in ("nexus", "fm26")):
            continue
        for data_dir in (candidate / "data", candidate / "nova_data"):
            if data_dir.is_dir() and (
                (data_dir / "openrouter.key").is_file() or
                (data_dir / "tavily.key").is_file()
            ):
                matches.append(data_dir)
    if len(matches) != 1:
        print("Não foi possível identificar uma única pasta de chaves NOVA.")
        for item in matches:
            print("Candidata:", item)
        print("Usa --data-dir /caminho/da/NOVA/data para selecionar a correta.")
        raise SystemExit(2)
    return matches[0]


def read_secret(base: Path, name: str) -> str:
    keyfile = base / name
    if keyfile.is_symlink():
        raise ValueError("Recusado: chave indicada por symlink.")
    if not keyfile.is_file():
        return ""
    raw = keyfile.read_text(encoding="utf-8").strip()
    if len(raw) > 300:
        raise ValueError("Chave com tamanho inesperado.")
    return raw


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, help="Pasta data da NOVA no Termux")
    args = parser.parse_args()
    home = Path.home().resolve()
    base = args.data_dir.resolve() if args.data_dir else find_nova_data(home)
    if "nova" not in str(base).lower() or any(
        bad in str(base).lower() for bad in ("nexus", "fm26")
    ):
        raise SystemExit("A pasta indicada não pertence à NOVA.")
    if not base.is_dir():
        raise SystemExit("A pasta data da NOVA não existe.")
    keys = {
        "openrouter": read_secret(base, "openrouter.key") or
                      os.environ.get("OPENROUTER_API_KEY", "").strip(),
        "tavily": read_secret(base, "tavily.key") or
                  os.environ.get("TAVILY_API_KEY", "").strip(),
    }
    if not any(keys.values()) or any(len(x) > 300 for x in keys.values()):
        raise SystemExit("Nenhuma chave NOVA válida encontrada. Não foi criado ficheiro.")
    out_dir = home / "storage" / "downloads"
    if not out_dir.is_dir():
        raise SystemExit("É necessário executar termux-setup-storage primeiro.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / ("NOVA_IMPORTAR_CHAVES_APAGAR_" + stamp + ".json")
    data = {"format": "nova-provider-import-v1", **keys}
    fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    print("Ficheiro NOVA criado em Downloads:", path.name)
    print("Na APK: Importar chaves > escolher ficheiro > confirmar.")
    print("IMPORTANTE: apaga o ficheiro de Downloads imediatamente após importar.")
    print("Não partilhes nem envies o JSON em chat, email ou GitHub.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as e:
        print("Erro ao exportar chaves NOVA:", type(e).__name__, file=sys.stderr)
        sys.exit(1)
