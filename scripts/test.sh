#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
python3 -m unittest discover -s tests -v
if command -v node >/dev/null; then
    node tests/test_browser_worker.cjs
fi
runner=${QMLTESTRUNNER:-$(command -v qmltestrunner || command -v qmltestrunner6 || true)}
if [[ -z "$runner" ]] && command -v qtpaths6 >/dev/null; then
    runner="$(qtpaths6 --query QT_INSTALL_BINS)/qmltestrunner"
fi
if [[ ! -x "$runner" ]]; then
    printf 'Qt Quick Test indisponível. Defina QMLTESTRUNNER apontando para o executável.\n' >&2
    exit 1
fi
QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}" "$runner" -input tests/qml
