#!/usr/bin/env python3
"""NOVA OPPO release updater: exact-hash, code-only, preview first.

Upgrade exactly server.py and index.html, never data, secrets, logs, SQLite or
other projects. Fail closed on unknown versions. No packages, network or
OpenRouter calls. A backup manifest permits explicit rollback after interruption.
"""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
EXPECTED_SOURCE = {
    "server.py": "61f805d81167145b94a88e05fd5990f14f1ff5d7e8efea260dc074ead44a8526",
    "index.html": "a18dbc1763031de3b991b0136a898581280f88d0551566bc5b181fe3f03d3dd4",
}
KNOWN_ORIGINS = {
    "server.py": (
        "7e3d60017b81b8f4722c049dc50f6353ed0798288a06af5df414cf3c1392c297",  # OPPO PR4
        "bfc313d499ed0e3487a6a1d0b90813276f9f54f1ee483918b1553a0cb91746a2",  # PR8
        "75babd8e434f801faf4f470c12052d735f8f6de39e46fd3326c4c9efcc644243",  # v1 consolidated
        "971aecea0b54fb1c881d76e80fded62788508ff4ae975ef8229a9bd0da74b201",  # V4
        "f41758b3ec2495c200ecdf8d6b9c39ddee121cfa7647f5edd911868baff9712d",  # V4.1 usage menu
        "283019470712aa1b75d8c81c6341f5c4a5457b41a07cd4ee48d95d5a4595d76d",  # V4.2 model advisor
        "791739df8bce46b84dd74ca163b56d3dc94f481dd127b0b4899488c87c83ee10",  # V4.3 modular improvements
        "61f805d81167145b94a88e05fd5990f14f1ff5d7e8efea260dc074ead44a8526",  # V4.4 source evidence
    ),
    "index.html": (
        "5dc51f5906c90ae8d284f207acd7e1c5081022920573c5280bd148aa205bb73f",  # PR4
        "8e6a92cd12827319351fa1df0c06a67f1242e4fbe8b766be9386e8bb110ae6ff",  # merged V3 PR8
        "9d997f9b4cc03b341564d9c7b9209c4e0db3e2a5828bc1824d2c75011d4b9b9d",  # v1 consolidated
        "d44a52391f98cb5d19d733ba5fc23d4c6eb54a2eed0da9c80ad81f697e38db65",  # V4
        "1db7acffd799c23f62c7d3c2bde58a63eeba6d218b719bb1b7173918430c4379",  # V4.1 usage menu
        "b84373b35bb4d0b50141bab178463ac6ccfdcfa5bae62a8723eb15c50fea457b",  # V4.2 model advisor
        "a18dbc1763031de3b991b0136a898581280f88d0551566bc5b181fe3f03d3dd4",  # V4.3 modular improvements
    ),
}
RUNTIME_MODULES = (
    "nova_research.py", "nova_investigate.py", "nova_codelab.py",
    "nova_lab_audit.py", "nova_files.py", "nova_uploads.py",
    "nova_intelligence.py", "nova_qualityloop.py", "nova_transparency.py",
)
UPGRADE_FILES = tuple(EXPECTED_SOURCE)
BACKUP_DIRNAME = ".nova-release-backups"

# Historical UI V3 from PR #8. This is the SHA-256 of the exact HTML
# structure INCLUDING its original upload JavaScript, but EXCLUDING only
# the contents between the unique <style> and </style> tags.
# A CSS-patched installed page may have a different full-file SHA without
# changing any DOM or executable JavaScript. Never weaken this layout pin.
KNOWN_V3_LAYOUT_SHA256 = "42a170cd4a1e9491290c2bbc583b599add78a98eaf0a45ea8e9c548ea446bf04"


def v3_layout_digest(blob):
    """Return the exact V3 DOM/JS fingerprint, ignoring ONLY CSS text.

    Any change to JavaScript, element IDs, text, attributes, markup, or
    externally linked resources changes the digest. Unknown UIs stay HOLD.
    """
    try:
        html = blob.decode("utf-8")
    except UnicodeError:
        return None
    if html.count("<style>") != 1 or html.count("</style>") != 1:
        return None
    before, _, rest = html.partition("<style>")
    css, _, after = rest.partition("</style>")
    if not after or not before:
        return None
    if ("/* NOVA MONO UI V2" not in css or "/* NOVA COMPACT V3" not in css):
        return None
    normalized = (before + "<style></style>" + after).encode("utf-8")
    return sha(normalized)


def is_approved_v3_css_only(blob):
    return v3_layout_digest(blob) == KNOWN_V3_LAYOUT_SHA256


def sha(data):
    return hashlib.sha256(data).hexdigest()


def regular_file(path):
    path = Path(path).expanduser().absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Link simbólico não autorizado: " + path.name)
    if not path.is_file() or not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Ficheiro regular ausente: " + path.name)
    return path


def candidate():
    raw = {}
    for name, expected in EXPECTED_SOURCE.items():
        src = regular_file(SOURCE / name)
        blob = src.read_bytes()
        if sha(blob) != expected:
            raise ValueError("Versão de origem não auditada: " + name)
        raw[name] = blob
    ast.parse(raw["server.py"].decode("utf-8"), filename="server.py")
    html = raw["index.html"].decode("utf-8")
    for marker in ("NOVA COMPACT V3", "NOVA MONO UI V2", "upload_state",
                   "chatDeliveryReceipt", "showChatDeliveryUnknown", "NOVA CLEAN CHAT V4",
                   "id=\"jumpLatest\"", "provenance-disclosure",
                   "id=\"modelAdvisorDrawer\"", "id=\"applyRecommendedModel\"",
                   "id=\"exportChatBtn\"", "model-compact"):
        if marker not in html:
            raise ValueError("Contrato da interface em falta: " + marker)
    return raw


def inspect(target, source_raw=None):
    target = Path(target).expanduser().absolute()
    if target == SOURCE or target in SOURCE.parents or SOURCE in target.parents:
        raise ValueError("Origem e destino não podem coincidir nem conter-se.")
    if target.is_symlink() or not target.is_dir():
        raise ValueError("Instalação NOVA não encontrada ou simbólica.")
    raw = source_raw if source_raw is not None else candidate()
    # The nine original NOVA runtime modules must be exactly those of the
    # candidate. We never change them as part of this minimal upgrade.
    for name in RUNTIME_MODULES:
        old = regular_file(target / name)
        new = regular_file(SOURCE / name)
        if sha(old.read_bytes()) != sha(new.read_bytes()):
            raise ValueError("Módulo instalado diferente; não sobrescrever: " + name)
    found = {}
    for name in UPGRADE_FILES:
        old = regular_file(target / name)
        blob = old.read_bytes()
        digest = sha(blob)
        accepted = digest in KNOWN_ORIGINS[name] or digest == EXPECTED_SOURCE[name]
        if name == "index.html" and not accepted:
            # The known OPPO UI V3 was installed as a CSS/label patch over PR4,
            # producing a distinct full-file SHA. Accept only a byte-exact
            # historic DOM + JavaScript match after stripping the CSS text.
            accepted = is_approved_v3_css_only(blob)
        if not accepted:
            raise ValueError("Ficheiro instalado desconhecido, HOLD: " + name +
                             " (" + digest[:16] + ")")
        found[name] = digest
    return found


def stopped(target, port):
    pid = target / "logs" / "nova.pid"
    if pid.is_symlink():
        raise ValueError("PID simbólico recusado.")
    if pid.is_file():
        pid_text = pid.read_text(encoding="utf-8").strip()
        if pid_text.isdigit():
            try:
                os.kill(int(pid_text), 0)
            except ProcessLookupError:
                pass
            else:
                raise ValueError("Servidor NOVA ainda em execução.")
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            raise ValueError("Porta NOVA ocupada; parar serviço antes de aplicar.")
    except ConnectionRefusedError:
        pass


def write_atomic(path, blob, mode=0o600):
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".nova-release-",
                                         mode="wb", delete=False) as f:
            tmp = Path(f.name)
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        tmp.chmod(mode)
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def write_manifest(folder, state):
    manifest = folder / "manifest.json"
    write_atomic(manifest, (json.dumps(state, indent=2, sort_keys=True) + "\n").encode(),
                 0o600)


def backup_root(target):
    root = target / BACKUP_DIRNAME
    if root.is_symlink():
        raise ValueError("Pasta de backup simbólica recusada.")
    root.mkdir(mode=0o700, exist_ok=True)
    if not root.is_dir():
        raise ValueError("Pasta de backup inválida.")
    return root


def restore_exact(target, folder, state):
    originals = state["original"]
    for name in UPGRADE_FILES:
        original = regular_file(folder / name).read_bytes()
        if sha(original) != originals[name]["sha256"]:
            raise ValueError("Backup corrompido: " + name)
        current = regular_file(target / name).read_bytes()
        if sha(current) not in (originals[name]["sha256"], EXPECTED_SOURCE[name]):
            raise ValueError("Alteração concorrente no destino; restaurar manualmente: " + name)
    for name in UPGRADE_FILES:
        original = (folder / name).read_bytes()
        write_atomic(target / name, original, state["original"][name]["mode"])


def install(target, port):
    new = candidate()
    before = inspect(target, new)
    if all(before[name] == EXPECTED_SOURCE[name] for name in UPGRADE_FILES):
        return {"status": "unchanged", "reason_code": "already_current",
                "allowed_actions": ["start_or_use_nova"], "recoverable": True}
    stopped(target, port)
    root = backup_root(target)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = Path(tempfile.mkdtemp(prefix="update-" + timestamp + "-", dir=root))
    originals = {}
    for name in UPGRADE_FILES:
        source = regular_file(target / name)
        blob = source.read_bytes()
        original_sha = sha(blob)
        if original_sha != before[name]:
            raise ValueError("Ficheiro alterado antes do backup: " + name)
        path = folder / name
        with path.open("xb") as out:
            out.write(blob)
            out.flush()
            os.fsync(out.fileno())
        path.chmod(0o600)
        originals[name] = {"sha256": original_sha, "mode": source.stat().st_mode & 0o777}
    state = {"version": 1, "status": "preparing", "target": str(target),
             "created_at": datetime.now(timezone.utc).isoformat(),
             "original": originals, "installed": EXPECTED_SOURCE,
             "data_modified": False}
    write_manifest(folder, state)
    try:
        for name in UPGRADE_FILES:
            path = regular_file(target / name)
            if sha(path.read_bytes()) != before[name]:
                raise ValueError("Ficheiro alterado durante atualização: " + name)
            write_atomic(path, new[name], originals[name]["mode"])
            if sha(path.read_bytes()) != EXPECTED_SOURCE[name]:
                raise ValueError("Verificação pós-escrita falhou: " + name)
        state["status"] = "installed"
        write_manifest(folder, state)
    except BaseException:
        try:
            restore_exact(target, folder, state)
            state["status"] = "failed_reverted"
            write_manifest(folder, state)
        except Exception:
            # Leave the manifest in preparing for an explicit rollback after
            # interruption; never silently assume that recovery has succeeded.
            pass
        raise
    return {"status": "installed", "backup": folder.name,
            "files": list(UPGRADE_FILES), "data_modified": False,
            "reason_code": "code_upgrade_confirmed",
            "allowed_actions": ["start_nova", "verify_health", "rollback_code_if_needed"],
            "recoverable": True}


def rollback(target, backup_id, port):
    if not re.fullmatch(r"update-\d{8}T\d{12}Z-[a-z0-9_-]+", backup_id):
        raise ValueError("Identificador de backup inválido.")
    root = target / BACKUP_DIRNAME
    if root.is_symlink():
        raise ValueError("Pasta de backup simbólica recusada.")
    folder = root / backup_id
    manifest = regular_file(folder / "manifest.json")
    if manifest.stat().st_size > 8192:
        raise ValueError("Manifesto demasiado grande.")
    state = json.loads(manifest.read_text(encoding="utf-8"))
    if state.get("target") != str(target) or state.get("version") != 1:
        raise ValueError("Backup de outra instalação/versão.")
    if state.get("status") not in ("installed", "preparing"):
        raise ValueError("Backup não permite rollback: " + str(state.get("status")))
    if state.get("installed") != EXPECTED_SOURCE or set(state.get("original", {})) != set(UPGRADE_FILES):
        raise ValueError("Contrato de backup inválido.")
    stopped(target, port)
    restore_exact(target, folder, state)
    state["status"] = "rolled_back"
    write_manifest(folder, state)
    return {"status": "rolled_back", "backup": backup_id,
            "data_modified": False, "allowed_actions": ["start_nova", "verify_health"],
            "reason_code": "original_code_restored"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--target", required=True)
    ap.add_argument("--port", type=int, default=18767)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--rollback", metavar="BACKUP_ID")
    args = ap.parse_args()
    try:
        if not 1024 <= args.port <= 65535:
            raise ValueError("Porta inválida.")
        target = Path(args.target).expanduser().absolute()
        if args.rollback:
            if not args.apply:
                raise ValueError("Rollback exige --apply.")
            result = rollback(target, args.rollback, args.port)
        elif args.apply:
            result = install(target, args.port)
        else:
            new = candidate()
            before = inspect(target, new)
            previous_ui = (target / "index.html").read_bytes()
            ui_provenance = (
                "exact_file_hash" if before["index.html"] in KNOWN_ORIGINS["index.html"]
                else "historical_v3_dom_and_javascript_exact_css_only"
            )
            result = {"status": "preview", "source_verified": True,
                      "installed": before, "candidate": EXPECTED_SOURCE,
                      "ui_provenance": ui_provenance,
                      "historical_v3_layout_verified": (
                          is_approved_v3_css_only(previous_ui)
                          if ui_provenance != "exact_file_hash" else None
                      ),
                      "reason_code": "hashes_checked",
                      "allowed_actions": ["stop_nova_then_apply"],
                      "data_modified": False}
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, OSError, json.JSONDecodeError, SyntaxError, UnicodeError) as exc:
        print(json.dumps({"status": "refused", "reason_code": "safety_guard",
                          "error": str(exc), "data_modified": False},
                         ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
