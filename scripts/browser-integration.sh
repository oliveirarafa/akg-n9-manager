#!/usr/bin/env bash
set -euo pipefail
browser="${1:-}"
extension="${2:-}"
case "$browser" in
    brave) profile=BraveSoftware/Brave-Browser ;;
    brave-origin) profile=BraveSoftware/Brave-Origin ;;
    chromium) profile=chromium ;;
    chrome) profile=google-chrome ;;
    *) printf '%s\n' "Uso: $0 {brave-origin|brave|chromium|chrome} {ID-da-extensão|--remove}" >&2; exit 2 ;;
esac
manifest="${XDG_CONFIG_HOME:-$HOME/.config}/$profile/NativeMessagingHosts/io.github.akgn9manager.streaming.json"
host="${XDG_DATA_HOME:-$HOME/.local/share}/akg-n9-manager/browser_context.py"
if [[ "$extension" == --remove ]]; then
    rm -f -- "$manifest"
    exit 0
fi
if [[ ! "$extension" =~ ^[a-p]{32}$ || ! -x "$host" ]]; then
    printf '%s\n' 'Informe o ID da extensão carregada e instale o backend antes de registrar a integração.' >&2
    exit 2
fi
/usr/bin/python3 - "$manifest" "$host" "$extension" <<'PY'
import json
from pathlib import Path
import sys

manifest, host, extension = sys.argv[1:]
path = Path(manifest)
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps({
    "name": "io.github.akgn9manager.streaming",
    "description": "Adaptive Audio Manager playback context",
    "path": str(Path(host).resolve()),
    "type": "stdio",
    "allowed_origins": [f"chrome-extension://{extension}/"],
}, indent=2) + "\n")
PY
