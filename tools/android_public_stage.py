"""Stage only the audited APK inputs from the public source tree."""
from hashlib import sha256
import os
from pathlib import Path
from shutil import copyfile, copytree
import subprocess
import sys

app = Path('android-prototype/app/src/main')
assets = app / 'assets'
python = app / 'python'
source_hashes = {
    Path('android-prototype/tools/patch_html.py'): '3c8194d13f174ce7244505a3b273830aab4248f9ee840f8849353c5afb004728',
    python / 'integrated_bootstrap.py': '1b3d896d0a28047c35f284dc56ae84e80d2e8ff6bd462bb989a1da783de7ac45',
}
for path, want in source_hashes.items():
    if sha256(path.read_bytes()).hexdigest() != want:
        raise SystemExit(f'Unexpected recovered source hash: {path}')
notices = Path('docs/distribution/third-party-notices')
if not (notices / 'THIRD-PARTY-NOTICES.md').is_file():
    raise SystemExit('Supply the complete reviewed distribution notices')
assets.mkdir(exist_ok=True)
if any(assets.iterdir()):
    raise SystemExit('Stage into a fresh checkout with an empty Android assets directory')
subprocess.run([
    sys.executable, '-B', 'android-prototype/tools/patch_html.py',
    'index.html', str(assets / 'index.html'),
], check=True)
if sha256((assets / 'index.html').read_bytes()).hexdigest() != 'e18ef23fca7617dd08213bd282eebfd5a8833de468ac70678e8ed8d349581666':
    raise SystemExit('Staged HTML differs from the archived release')

for name in ('bootstrap.py', 'free_chat.py', 'native_engine.py'):
    (python / name).unlink(missing_ok=True)
for path in [Path('server.py'), *sorted(Path('.').glob('nova_*.py'))]:
    copyfile(path, python / path.name)
expected = {
    'integrated_bootstrap', 'local_chat', 'local_history', 'local_provider',
    'nova_android_intelligence', 'nova_android_relevance', 'nova_codelab',
    'nova_files', 'nova_intelligence', 'nova_investigate', 'nova_lab_audit',
    'nova_qualityloop', 'nova_research', 'nova_transparency', 'nova_uploads', 'server',
}
if {p.name for p in python.iterdir()} != {f'{name}.py' for name in expected}:
    raise SystemExit('Unexpected Python payload')
for path in python.glob('*.py'):
    compile(path.read_bytes(), path.name, 'exec')

copytree(notices, assets / 'licenses')
copyfile('LICENSE', assets / 'licenses/GPL-3.0.txt')
copyfile('NOTICE.md', assets / 'licenses/PROJECT-NOTICE.md')

ndk = Path(os.environ['ANDROID_HOME']) / 'ndk/27.2.12479018'
ndk_notices = {
    'NOTICE': '4d5224d1c0b54ffa88b0dc0088191638fdbb7227835095dfb98f7f66b416a323',
    'NOTICE.toolchain': 'cbe3237be53c0a819f8df6aac5358fdee848eee3b6571b4e2ca20767ebd7465e',
}
for name, want in ndk_notices.items():
    data = (ndk / name).read_bytes()
    if sha256(data).hexdigest() != want:
        raise SystemExit(f'Unexpected NDK notice hash: {name}')
    (assets / 'licenses' / f'NDK-r27c-{name}').write_bytes(data)
