#!/data/data/com.termux/files/usr/bin/bash
# Runs only synthetic tests; never starts the operational NOVA or installs packages.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export NOVA_OFFLINE=1
unset OPENROUTER_API_KEY
# Installed copies have no .git; do not borrow a parent repository's revision.
REVISION='oppo-installed-copy'
if [[ -e "$ROOT/.git" ]] && command -v git >/dev/null 2>&1; then
  if GIT_REVISION="$(git -C "$ROOT" rev-parse --verify HEAD 2>/dev/null)" && [[ -n "$GIT_REVISION" ]]; then
    REVISION="$GIT_REVISION"
  fi
fi
mkdir -p reports
python3 evaluations/run_tests.py
python3 evaluations/engine.py --revision "$REVISION" --output reports/termux-evaluation.json
