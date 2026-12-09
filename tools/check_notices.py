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
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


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


def embedded_python(apk):
    """Top-level vendored packages inside the Chaquopy archives, as (archive, path)."""
    found = set()
    def tops(archive, depth_dirs):
        zz = ZipFile(io.BytesIO(apk.read(f'assets/chaquopy/{archive}')))
        for n in zz.namelist():
            p = n.rstrip('/').split('/')
            for d in depth_dirs:
                k = len(d)
                if p[:k] == d and len(p) > k:
                    found.add((archive, '/'.join(d + [p[k]])))
            if not depth_dirs and len(p) >= 1:
                found.add((archive, p[0]))
    tops('bootstrap.imy', [['pkg_resources', '_vendor']])
    tops('bootstrap.imy', [['java', '_vendor']])
    zz = ZipFile(io.BytesIO(apk.read('assets/chaquopy/bootstrap.imy')))
    found.update(('bootstrap.imy', n.split('/')[0]) for n in zz.namelist() if n.split('/')[0].endswith('.dist-info'))
    tops('requirements-common.imy', [])
    return found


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
        for name, want in req['generated_notices'].items():
            if name not in shipped:
                errors.append(f'generated notice missing from APK: {name}')
            elif want.startswith('sha256:'):
                if sha256(shipped[name]).hexdigest() != want[7:]:
                    errors.append(f'generated notice has unexpected hash: {name}')
            elif (root / want).read_bytes() != shipped[name]:
                errors.append(f'generated notice differs from {want}: {name}')
        for n in shipped:
            if n not in req['generated_notices'] and not (notices / n).is_file():
                errors.append(f'shipped notice not in repository: {n}')
        covered = {(e['archive'], e['prefix']) for e in req['embedded'] if e['archive']}
        found = embedded_python(apk)
        for archive, path in sorted(found - covered):
            if not path.endswith('/__init__.pyc') and path != '__init__.pyc':
                errors.append(f'embedded package without notice mapping: {archive}:{path}')
        names = set(apk.namelist())
        for e in req['embedded']:
            present = e['prefix'] in names if e['archive'] is None else (e['archive'], e['prefix']) in found
            if not present:
                continue
            for nt in e['notices']:
                if nt['file'] not in shipped:
                    errors.append(f"{e['prefix']}: notice {nt['file']} missing from APK")
                    continue
                if (notices / nt['file']).read_bytes() != shipped[nt['file']]:
                    errors.append(f"{e['prefix']}: {nt['file']} differs from repository copy")
                if nt['sentinel'] not in shipped[nt['file']].decode('utf-8', 'replace'):
                    errors.append(f"{e['prefix']}: {nt['file']} lacks required text {nt['sentinel']!r}")
    return errors


if __name__ == '__main__':
    problems = check(sys.argv[1])
    print('\n'.join(problems) or 'NOTICES_OK')
    sys.exit(1 if problems else 0)
