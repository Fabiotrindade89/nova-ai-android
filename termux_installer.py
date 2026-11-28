"""Reversible NOVA installer. Default: read-only plan, no package installation.

The CLI applies changes only on Termux ARM64 with --apply. No server start,
network requests, credential use, or automatic data migrations.
Data files (including credentials, if present) are copied only for backup.
"""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import sqlite3
import sys
import tempfile

SOURCE = Path(__file__).resolve().parent
FILES = ('.gitignore', 'server.py', 'index.html', 'nova_research.py', 'nova_investigate.py', 'nova_codelab.py',
         'nova_lab_audit.py', 'nova_files.py', 'nova_uploads.py', 'nova_intelligence.py',
         'nova_qualityloop.py', 'nova_transparency.py', 'termux_installer.py',
         'iniciar.sh', 'parar.sh', 'configurar_chave.sh', 'testar.sh', 'instalar_termux.sh', 'README.md',
         'evaluations/serve_browser_fixture.py', 'evaluations/termux_smoke.sh', 'evaluations/browser_smoke.cjs', 'evaluations/engine.py', 'evaluations/worker.py', 'evaluations/cases.json', 'evaluations/baseline_contracts.json', 'evaluations/run_tests.py',
         'docs/RELEASE_READINESS.md'
         ) + tuple('tests/'+p.name for p in sorted((SOURCE/'tests').glob('test_*.py')))



def safe(path):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Links simbólicos não são permitidos.')
    return path.resolve()


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ensure_stopped(target):
    pidfile = safe(target / 'logs/nova.pid')
    if pidfile.exists():
        value = pidfile.read_text().strip()
        if value.isdigit():
            try:
                os.kill(int(value), 0)
            except ProcessLookupError:
                pass
            else:
                raise ValueError('Pára primeiro o processo NOVA registado com parar.sh.')
    try:
        conn = socket.create_connection(('127.0.0.1', int(os.environ.get('NOVA_PORT', '8765'))), timeout=1)
    except ConnectionRefusedError:
        return
    else:
        conn.close()
        raise ValueError('Porta NOVA ocupada. Pára o servidor antes de instalar ou reverter.')


def plan(target, source=SOURCE):
    target, source = safe(target), safe(source)
    if target == source or target in source.parents or source in target.parents:
        raise ValueError('O destino deve ser separado da pasta de origem.')
    if os.environ.get('NOVA_DATA_DIR') and Path(os.environ['NOVA_DATA_DIR']).expanduser().absolute() != target / 'data':
        raise ValueError('NOVA_DATA_DIR personalizado exige backup e migração manual; instalador recusado.')
    for name in FILES:
        src, dst = safe(source / name), safe(target / name)
        if not src.is_file() or (dst.exists() and not dst.is_file()):
            raise ValueError('Ficheiro de aplicação ausente ou destino inválido: ' + name)
    for name in ('data', 'logs', '.nova-backups'):
        folder=safe(target/name)
        if folder.exists():
            for entry in folder.rglob('*'): safe(entry)
    if target.exists() and any(target.iterdir()) and not (target/'server.py').is_file():
        raise ValueError('Destino ocupado por outra aplicação.')
    if (target/'server.py').exists():
        baseline=json.loads((source/'evaluations/baseline_contracts.json').read_text())
        if fingerprint(target/'server.py') not in (baseline['sha256']['server.py'],fingerprint(source/'server.py')):
            raise ValueError('Servidor desconhecido: instalação cruzada recusada.')
    return {'target': str(target), 'files': list(FILES), 'data': 'Preservados, com backup SQLite consistente.',
            'starts_server': False, 'installs_packages': False}


def copy_file(source, target, mode=0o600):
    safe(source)
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.nova-stage-', delete=False) as out:
        staged = Path(out.name)
        try:
            with source.open('rb') as inp:
                shutil.copyfileobj(inp, out)
        except BaseException:
            staged.unlink(missing_ok=True)
            raise
    try:
        staged.chmod(mode)
        os.replace(staged, target)
    finally:
        staged.unlink(missing_ok=True)


def db_backup(source, target):
    safe(source)
    with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as src:
        with sqlite3.connect(target) as dst:
            src.backup(dst)
    target.chmod(0o600)


def validate_schema(database):
    """Fail before replacing code when an unknown device schema is present."""
    contracts=json.loads((SOURCE/'evaluations/baseline_contracts.json').read_text())
    expected=contracts['tables']
    with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as con:
        tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables-set(expected): raise ValueError('Esquema incompatível: tabelas desconhecidas')
        for table in tables:
            actual=[{'name':r[1],'type':r[2]} for r in con.execute('PRAGMA table_info('+table+')')]
            if actual != expected[table]: raise ValueError('Esquema existente incompatível: '+table)


def install(target, source=SOURCE):
    target, source = safe(target), safe(source)
    info = plan(target, source)
    ensure_stopped(target)
    database = safe(target / 'data/nova.sqlite3')
    if database.exists():
        validate_schema(database)
    if all((target/name).is_file() and fingerprint(target/name)==fingerprint(source/name) for name in FILES):
        return {**info, 'status':'unchanged'}
    # Validate the whole package before writing the first installed file.
    for name in FILES:
        src = source / name
        if src.suffix == '.py':
            compile(src.read_text(encoding='utf-8'), name, 'exec', ast.PyCF_ONLY_AST)
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    backup_root = safe(target / '.nova-backups')
    backup_root.mkdir(mode=0o700, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix='v1-', dir=backup_root))
    original = {}
    for name in FILES:
        if (target / name).exists():
            copy_file(target / name, backup / 'code' / name)
            original[name] = {'mode': (target / name).stat().st_mode & 0o777,
                              'sha256': fingerprint(backup / 'code' / name)}
    data = safe(target / 'data')
    database = safe(data / 'nova.sqlite3')
    if database.exists():
        db_backup(database, backup / 'nova.sqlite3')
    if data.exists():
        shutil.copytree(data, backup/'data', ignore=shutil.ignore_patterns('nova.sqlite3','nova.sqlite3-wal','nova.sqlite3-shm'))
    state = {'target':str(target), 'had_data':data.exists(), 'schema_version': 1, 'created_at': datetime.now(timezone.utc).isoformat(), 'original': original,
             'database_sha256': fingerprint(backup/'nova.sqlite3') if database.exists() else None,
             'had_db': database.exists(), 'installed_hashes': {}, 'status': 'preparing'}
    state_path = backup / 'manifest.json'
    state_path.write_text(json.dumps(state, indent=2) + '\n')
    try:
        for name in FILES:
            src, dst = source / name, target / name
            copy_file(src, dst, 0o700 if dst.suffix == '.sh' else 0o600)
            state['installed_hashes'][name] = fingerprint(dst)
        state['status'] = 'installed'
        state_path.write_text(json.dumps(state, indent=2) + '\n')
    except BaseException:
        for name in FILES:
            if name in original:
                copy_file(backup / 'code' / name, target / name, original[name]['mode'])
            else:
                (target / name).unlink(missing_ok=True)
        state['status'] = 'failed_and_reverted'
        state_path.write_text(json.dumps(state, indent=2) + '\n')
        raise
    return {**info, 'backup': backup.name, 'status': 'installed', 'note': 'Servidor não iniciado. Nenhuma credencial foi usada para rede.'}


def rollback(target, backup_id):
    target = safe(target)
    if not isinstance(backup_id, str) or not backup_id.startswith('v1-') or '/' in backup_id or '\\' in backup_id or '..' in backup_id:
        raise ValueError('Identificador de backup inválido.')
    ensure_stopped(target)
    backup = safe(target / '.nova-backups' / backup_id)
    manifest = safe(backup / 'manifest.json')
    if manifest.stat().st_size > 50_000:
        raise ValueError('Manifesto inválido.')
    state = json.loads(manifest.read_text())
    hashes, original = state.get('installed_hashes', {}), state.get('original', {})
    if state.get('target') != str(target): raise ValueError('Backup pertence a outra instalação.')
    if state.get('status') != 'installed' or set(hashes) != set(FILES) or not set(original) <= set(FILES):
        raise ValueError('Backup não representa uma instalação concluída.')
    for name, expected in hashes.items():
        current = safe(target / name)
        if not current.is_file() or fingerprint(current) != expected:
            raise ValueError('Ficheiro alterado após instalação; rollback recusado: ' + name)
        if name in original and fingerprint(safe(backup / 'code' / name)) != original[name]['sha256']:
            raise ValueError('Backup de código alterado.')
    database = safe(target / 'data/nova.sqlite3')
    if state['had_db'] and not safe(backup / 'nova.sqlite3').is_file():
        raise ValueError('Backup de dados ausente.')
    if state['had_db'] and fingerprint(backup/'nova.sqlite3') != state.get('database_sha256'):
        raise ValueError('Backup SQLite alterado.')
    for folder in (target/'data', backup/'data'):
        safe(folder)
        if folder.exists():
            for entry in folder.rglob('*'): safe(entry)
    # Keep a consistent copy of post-upgrade data before restoring the old DB.
    if database.exists():
        db_backup(database, backup / 'post-install.sqlite3')
    if (target/'data').exists():
        shutil.copytree(target/'data',backup/'post-install-data',ignore=shutil.ignore_patterns('nova.sqlite3','nova.sqlite3-wal','nova.sqlite3-shm'))
    if state['had_db']:
        with sqlite3.connect((backup / 'nova.sqlite3').as_uri() + '?mode=ro', uri=True) as src:
            with sqlite3.connect(database) as dst:
                src.backup(dst)
    # Restore non-database files; retain later versions in post-install-data.
    data=target/'data'
    if data.exists():
        for entry in list(data.iterdir()):
            if entry.name in ('nova.sqlite3','nova.sqlite3-wal','nova.sqlite3-shm'): continue
            if entry.is_dir(): shutil.rmtree(entry)
            else: entry.unlink()
    if (backup/'data').exists(): shutil.copytree(backup/'data',data,dirs_exist_ok=True)
    for name in FILES:
        if name in original:
            copy_file(backup / 'code' / name, target / name, original[name]['mode'])
        else:
            (target / name).unlink()
    state['status'] = 'rolled_back'
    manifest.write_text(json.dumps(state, indent=2) + '\n')
    return {'status': 'rolled_back', 'data_after_install_saved': 'post-install.sqlite3' if database.exists() else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--rollback', metavar='BACKUP_ID')
    args = parser.parse_args()
    try:
        if (args.apply or args.rollback) and (os.environ.get('PREFIX') != '/data/data/com.termux/files/usr' or platform.machine() not in ('aarch64', 'arm64')):
            raise ValueError('Aplicação e rollback exigem Android/Termux ARM64. O plano pode ser visto noutro sistema.')
        if args.rollback and not args.apply:
            raise ValueError('Rollback exige --apply explícito.')
        result = rollback(args.target, args.rollback) if args.rollback else (install(args.target) if args.apply else plan(args.target))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, sqlite3.Error) as exc:
        print('Instalação recusada: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
