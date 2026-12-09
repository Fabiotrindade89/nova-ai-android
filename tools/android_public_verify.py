"""Reject non-AArch64 or misaligned native payloads and private build markers."""
from hashlib import sha256
from io import BytesIO
import marshal
from pathlib import Path
import re
import struct
import sys
from zipfile import ZipFile

private_path = re.compile(rb'(?:/home/runner/work/|/data/data/com\.termux/files/home/|/Users/)[^\x00\r\n]{0,240}(?:/vendor/llama\.cpp/|/native/)')
private_repo = re.compile(rb'(?i)nova[-_]ai[-_]oppo[-_]private')
credential_archive = re.compile(r'(?:^|/)(?:[^/]+\.(?:jks|keystore|p12|sqlite3?|db|gguf|key|env|bak)|backups?/.*)$', re.I)
credentials = re.compile(rb'(?i)-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----|\b(?:sk-or-v1-[a-z0-9_-]{35,}|tvly-[a-z0-9_-]{20,}|github_pat_[a-z0-9_]{30,})\b')


def inspect(archive, prefix=''):
    if archive.testzip() is not None:
        raise SystemExit(f'Broken ZIP CRC: {prefix or "APK"}')
    for name in archive.namelist():
        if name.endswith('/'):
            continue
        if credential_archive.search(name):
            raise SystemExit(f'Unexpected data or credential payload: {prefix + name}')
        content = archive.read(name)
        if credentials.search(content) or private_repo.search(content):
            raise SystemExit(f'Sensitive value detected in {prefix + name}')
        if name.endswith('.imy') or content.startswith(b'PK\x03\x04'):
            with ZipFile(BytesIO(content)) as nested:
                inspect(nested, prefix + name + '!')
        if name.endswith('.so'):
            if content[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', content, 18)[0] != 183:
                raise SystemExit(f'Unexpected ELF architecture: {prefix + name}')
            offset = struct.unpack_from('<Q', content, 32)[0]
            entry_size, count = struct.unpack_from('<HH', content, 54)
            loads = [
                struct.unpack_from('<Q', content, i + 48)[0]
                for i in range(offset, offset + entry_size * count, entry_size)
                if struct.unpack_from('<I', content, i)[0] == 1
            ]
            print(prefix + name, 'PT_LOAD alignment', loads)
            if not loads or min(loads) < 16384 or private_path.search(content):
                raise SystemExit(f'Native payload fails distribution checks: {prefix + name}')


def normalized_code(code):
    return (code.co_argcount, code.co_posonlyargcount, code.co_kwonlyargcount,
            code.co_nlocals, code.co_stacksize, code.co_flags, code.co_code,
            code.co_names, code.co_varnames, code.co_freevars, code.co_cellvars,
            code.co_name, code.co_qualname, code.co_exceptiontable,
            tuple(normalized_code(c) if isinstance(c, type(code)) else c
                  for c in code.co_consts))


with ZipFile(Path(sys.argv[1])) as apk:
    required = {
        'assets/index.html', 'lib/arm64-v8a/libnova_local.so',
        'assets/licenses/GPL-3.0.txt', 'assets/licenses/THIRD-PARTY-NOTICES.md',
    }
    if required - set(apk.namelist()):
        raise SystemExit('A required payload or notice is missing')
    inspect(apk)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_notices
    notice_errors = check_notices.check(sys.argv[1])
    if notice_errors:
        raise SystemExit('Notice reconciliation failed: ' + '; '.join(notice_errors))
    src = Path('android-prototype/app/src/main')
    for asset in (src / 'assets').rglob('*'):
        if asset.is_file():
            relpath = asset.relative_to(src).as_posix()
            if apk.read(relpath) != asset.read_bytes():
                raise SystemExit(f'Staged asset mismatch: {relpath}')
    elf = apk.read('lib/arm64-v8a/libnova_local.so')
    for name in ('engine.cpp', 'engine.h', 'jni.cpp', 'diagnostics.cpp', 'diagnostics.h', 'chat_output.h'):
        data = (Path('android-prototype/native') / name).read_bytes()
        if sha256(data).hexdigest().encode() not in elf:
            raise SystemExit(f'Native source fingerprint missing: {name}')
    with ZipFile(BytesIO(apk.read('assets/chaquopy/app.imy'))) as bundle:
        actual = {p for p in bundle.namelist() if p.endswith(('.py', '.pyc'))}
        sources = sorted((src / 'python').glob('*.py'))
        if actual != {p.with_suffix('.pyc').name for p in sources}:
            raise SystemExit('APK Python module list differs from staging')
        for p in sources:
            code = marshal.loads(bundle.read(p.with_suffix('.pyc').name)[16:])
            if not any(normalized_code(compile(p.read_bytes(), p.name, 'exec', optimize=i))
                       == normalized_code(code) for i in range(3)):
                raise SystemExit(f'APK Python bytecode mismatch: {p.name}')
    print('Staged asset bytes, native source fingerprints and normalized Python bytecode verified.')
