#!/usr/bin/env bash
set -euo pipefail
plasmashell --version
printf 'Sessão %s\n' "${XDG_SESSION_TYPE:-indisponível}"
command -v kpackagetool6
command -v plasmawindowed
command -v akg-n9-manager || true
backend=${1:-$(command -v n9ctrl || true)}
if [[ -z "$backend" || ! -x "$backend" ]]; then
    printf 'Instale o N9Ctrl seguindo https://github.com/FosioDev/n9ctrl\n' >&2
    exit 1
fi
printf 'N9Ctrl %s\n' "$backend"
if command -v go >/dev/null; then
    go version -m "$backend" | sed -n '1,3p'
fi
timeout 24 "$backend" status --json
