#!/usr/bin/env python3
"""Read-only provenance report for the actual NOVA OPPO installation.

Never reads data/ contents, credentials, logs, other projects or user prompts.
Never connects to a network, changes installed files or uploads anything.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TRACKED = (
    "server.py", "index.html",
    "nova_research.py", "nova_investigate.py", "nova_codelab.py",
    "nova_lab_audit.py", "nova_files.py", "nova_uploads.py",
    "nova_intelligence.py", "nova_qualityloop.py", "nova_transparency.py",
    "iniciar.sh", "parar.sh", "configurar_chave.sh", "testar.sh",
)
NINE_MODULES = tuple(p for p in TRACKED if p.startswith("nova_") and p.endswith(".py"))
UI_MARKERS = ("NOVA COMPACT V3", "NOVA MONO UI V2", "NOVA STABLE UI POLISH")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def javascript_digest(page):
    if page.count("<script>") != 1 or page.count("</script>") != 1:
        return None
    start = page.index("<script>")
    end = page.index("</script>", start) + len("</script>")
    return digest(page[start:end].encode("utf-8"))


def fingerprint_file(path):
    if path.is_symlink():
        raise ValueError("Link simbólico recusado: " + path.name)
    if not path.exists():
        return {"status": "absent"}
    if not path.is_file():
        raise ValueError("Não é ficheiro regular: " + path.name)
    data = path.read_bytes()
    return {"status": "present", "sha256": digest(data), "bytes": len(data)}


def report(source, installed):
    source = Path(source).expanduser().absolute()
    installed = Path(installed).expanduser().absolute()
    for folder in (source, installed):
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError("Diretoria inválida ou simbólica")
    if source.resolve() == installed.resolve():
        raise ValueError("Fonte e instalação não podem ser iguais")
    files = {}
    for filename in TRACKED:
        candidate = fingerprint_file(source / filename)
        active = fingerprint_file(installed / filename)
        files[filename] = {
            "installed": active,
            "matches_candidate": (
                active["sha256"] == candidate["sha256"]
                if active["status"] == "present" and candidate["status"] == "present"
                else None
            ),
        }
    installed_page = installed / "index.html"
    source_page = source / "index.html"
    ui = {"theme_marker": None, "javascript_matches_candidate": None}
    if installed_page.is_file():
        raw = installed_page.read_text(encoding="utf-8")
        ui["theme_marker"] = next((m for m in UI_MARKERS if m in raw), "unknown")
        if source_page.is_file():
            source_js = javascript_digest(source_page.read_text(encoding="utf-8"))
            installed_js = javascript_digest(raw)
            ui["javascript_matches_candidate"] = (
                installed_js == source_js if installed_js and source_js else None
            )
    database = installed / "data" / "nova.sqlite3"
    if database.is_symlink():
        raise ValueError("Base de dados simbólica recusada")
    return {
        "schema": "nova_oppo_code_baseline_v1",
        "operation": "read_only_offline",
        "tracked_allowlist_only": True,
        "includes_data_contents": False,
        "includes_credentials": False,
        "uploads": False,
        "source": "nova_stable_source",
        "target": "NOVA_V1_APP",
        "code": files,
        "ui": ui,
        "database_present": database.is_file(),
        "nine_modules_present": all(
            files[name]["installed"]["status"] == "present" for name in NINE_MODULES
        ),
        "server_matches_candidate": files["server.py"]["matches_candidate"],
        "ready_to_claim_exact_git_baseline": all(
            row["matches_candidate"] is True for row in files.values()
        ),
        "note": "Um hash diferente não indica por si só código mais novo ou defeituoso.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default=str(Path.home() / "NOVA_V1_APP"))
    args = parser.parse_args()
    try:
        result = report(ROOT, args.target)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (ValueError, OSError, UnicodeError) as error:
        print("DIAGNÓSTICO RECUSADO:", error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
