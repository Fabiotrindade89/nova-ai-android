#!/usr/bin/env python3
"""Guarded, optional code-only update of NOVA OPPO's two known authorized server versions.

Preview by default. Never changes data/, secrets, other apps, or opens a model.
Apply/rollback require a stopped server and explicit --apply.
"""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import socket
import stat
import sys
import tempfile

SUPPORTED_BASES = {
    "7e3d60017b81b8f4722c049dc50f6353ed0798288a06af5df414cf3c1392c297": "OPPO PR4",
    "bfc313d499ed0e3487a6a1d0b90813276f9f54f1ee483918b1553a0cb91746a2": "OPPO UI V3 + pesquisa",
}
CANDIDATE_SHA256 = "75babd8e434f801faf4f470c12052d735f8f6de39e46fd3326c4c9efcc644243"
SOURCE = Path(__file__).resolve().parents[1] / "server.py"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def regular(path):
    path = Path(path).expanduser().absolute()
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("Link simbólico no caminho; operação recusada")
    if not path.is_file() or not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Ficheiro regular ausente: " + path.name)
    return path


def validate_source():
    source = regular(SOURCE)
    raw = source.read_bytes()
    if digest(raw) != CANDIDATE_SHA256:
        raise ValueError("Código candidato não corresponde à revisão auditada")
    ast.parse(raw.decode("utf-8"), filename="server.py")
    for needle in (b"def upload_state(", b"def is_nova_identity_question(",
                   b"def is_self_capability_question(", b"SELF_CAPABILITY_CONTEXT",
                   b"SELF_CAPABILITY_CURRENT_FACTS", b"_self_capability_prompt_history"):
        if needle not in raw:
            raise ValueError("Candidato perdeu um contrato do runtime OPPO")
    return raw


def ensure_stopped(folder, port):
    pidfile = folder / "logs" / "nova.pid"
    if pidfile.is_symlink():
        raise ValueError("PID registado com link simbólico")
    if pidfile.is_file():
        value = pidfile.read_text(encoding="utf-8").strip()
        if value.isdigit():
            try:
                os.kill(int(value), 0)
            except ProcessLookupError:
                pass
            else:
                raise ValueError("Servidor NOVA ainda em execução. Parar antes de aplicar.")
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            raise ValueError("Porta NOVA ainda ocupada. Parar antes de aplicar.")
    except ConnectionRefusedError:
        pass


def atomic_write(target, content, mode):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".nova-server-", delete=False) as f:
            temp = Path(f.name)
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        temp.chmod(mode)
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def backup_folder(target):
    folder = target.parent / ".nova-code-backups"
    if folder.is_symlink():
        raise ValueError("Pasta de backup simbólica recusada")
    folder.mkdir(mode=0o700, exist_ok=True)
    if not folder.is_dir():
        raise ValueError("Destino do backup inválido")
    return folder


def update(target, source_bytes, port):
    old = target.read_bytes()
    state = digest(old)
    if state == CANDIDATE_SHA256:
        return "JÁ ATUALIZADO"
    if state not in SUPPORTED_BASES:
        raise ValueError("Servidor diferente das duas versões autorizadas: " + state)
    ensure_stopped(target.parent, port)
    folder = backup_folder(target)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = folder / ("server-" + timestamp + "-" + state[:12] + ".py")
    with backup.open("xb") as out:
        out.write(old)
        out.flush()
        os.fsync(out.fileno())
    backup.chmod(0o600)
    if digest(target.read_bytes()) != state:
        raise ValueError("Servidor alterado entretanto; backup retido, sem atualização")
    atomic_write(target, source_bytes, target.stat().st_mode & 0o777)
    return "APLICADO; backup local: " + str(backup)


def rollback(target, backup_name, port):
    if not re.fullmatch(r"server-\d{8}T\d{12}Z-[a-f0-9]{12}\.py", backup_name):
        raise ValueError("Nome de backup inválido")
    if digest(target.read_bytes()) != CANDIDATE_SHA256:
        raise ValueError("Rollback recusado: servidor não é o candidato auditado")
    folder = backup_folder(target)
    backup = regular(folder / backup_name)
    original = backup.read_bytes()
    old_digest = digest(original)
    if old_digest not in SUPPORTED_BASES or not backup_name.endswith("-" + old_digest[:12] + ".py"):
        raise ValueError("Backup não corresponde a uma origem autorizada")
    ensure_stopped(target.parent, port)
    atomic_write(target, original, target.stat().st_mode & 0o777)
    return "ROLLBACK OK"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default=str(Path.home() / "NOVA_V1_APP"))
    parser.add_argument("--port", type=int, default=18767)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--rollback", metavar="BACKUP_FILENAME")
    args = parser.parse_args()
    try:
        if not 1024 <= args.port <= 65535:
            raise ValueError("Porta inválida")
        folder = Path(args.target).expanduser().absolute()
        target = regular(folder / "server.py")
        if folder.resolve() == SOURCE.parent.resolve():
            raise ValueError("Não atualizar a fonte")
        candidate = validate_source()
        installed = digest(target.read_bytes())
        print("NOVA código apenas — revisão de segurança")
        print("INSTALADO:", installed)
        print("CANDIDATO:", digest(candidate))
        print("DATA/KEY/UI: não tocados")
        if args.rollback:
            if not args.apply:
                raise ValueError("Rollback requer --apply")
            print(rollback(target, args.rollback, args.port))
        elif args.apply:
            print(update(target, candidate, args.port))
        else:
            print("PREVIEW: não modifica nada")
            print("Compatível com as versões conhecidas:", installed in SUPPORTED_BASES or installed == CANDIDATE_SHA256)
        return 0
    except (ValueError, OSError, UnicodeError, SyntaxError) as error:
        print("RECUSADO:", error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
