"""Reconcile an APK's native/extension payloads with the notice files it ships.

Usage: python tools/check_notices.py APK
Every .so (lib/, bootstrap-native/, the stdlib archive) must belong to a component in
docs/distribution/notice-requirements.json; each component's notice file must be in
assets/licenses/, identical to the repository copy, and contain ITS OWN sentinels.
The index THIRD-PARTY-NOTICES.md never satisfies a requirement.
"""
import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
GENERATED = ('GPL-3.0.txt', 'PROJECT-NOTICE.md', 'NDK-r27c-NOTICE', 'NDK-r27c-NOTICE.toolchain')


def payload_names(apk):
    names = set()
    def add(path):
        base = path.rsplit('/', 1)[-1]
        if base.endswith('.so'):
            names.add(base.split('.cpython')[0].removesuffix('.so'))
    for n in apk.namelist():
        add(n)
    for n in apk.namelist():
        if n.endswith('.imy') and 'stdlib-arm64' in n:
            for m in ZipFile(io.BytesIO(apk.read(n))).namelist():
                add(m)
    return names


def check(apk_path, root=ROOT):
    req = json.loads((root / 'docs/distribution/notice-requirements.json').read_text(encoding='utf-8'))
    notices = root / 'docs/distribution/third-party-notices'
    errors = []
    with ZipFile(apk_path) as apk:
        shipped = {n[len('assets/licenses/'):]: apk.read(n) for n in apk.namelist() if n.startswith('assets/licenses/') and not n.endswith('/')}
        known = {p for c in req['components'] for p in c['provides']} | set(req['psf_modules']) | set(req['platform_modules'])
        for name in sorted(payload_names(apk) - known):
            errors.append(f'payload without component mapping: {name}')
        for c in req['components']:
            f = c['notice']
            if f is None:
                continue
            if f not in shipped:
                errors.append(f"{c['id']}: notice {f} missing from APK")
                continue
            if (notices / f).read_bytes() != shipped[f]:
                errors.append(f"{c['id']}: {f} differs from repository copy")
            text = shipped[f].decode('utf-8', 'replace')
            for s in c['sentinels']:
                if s not in text:
                    errors.append(f"{c['id']}: {f} lacks required text {s!r}")
        for n in shipped:
            if n not in GENERATED and not (notices / n).is_file():
                errors.append(f'shipped notice not in repository: {n}')
    return errors


if __name__ == '__main__':
    problems = check(sys.argv[1])
    print('\n'.join(problems) or 'NOTICES_OK')
    sys.exit(1 if problems else 0)
