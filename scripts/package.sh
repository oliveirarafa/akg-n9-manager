#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
target="$PWD/akg-n9-manager.plasmoid"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp -a package/. "$tmp/"
if command -v msgfmt >/dev/null && [[ -f po/pt_BR/widget.po ]]; then
    mkdir -p "$tmp/contents/locale/pt_BR/LC_MESSAGES"
    msgfmt --check -o "$tmp/contents/locale/pt_BR/LC_MESSAGES/plasma_applet_io.github.akgn9manager.plasmoid.mo" po/pt_BR/widget.po
fi
(cd "$tmp" && zip -q -r widget.zip metadata.json contents)
mv -- "$tmp/widget.zip" "$target"
printf '%s\n' "$target"

if [[ "${1:-}" == --bundle ]]; then
    tar --exclude=__pycache__ -czf akg-n9-manager-install.tar.gz -- akg-n9-manager.plasmoid         backend browser package/contents/data audio LICENSE docs/RESTAURACAO.md docs/COMPATIBILIDADE.md         docs/INSTALACAO.md docs/TESTES.md scripts/install.sh scripts/browser-integration.sh scripts/uninstall.sh scripts/doctor.sh
    printf '%s\n' "$PWD/akg-n9-manager-install.tar.gz"
fi
