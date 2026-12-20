#!/usr/bin/env bash
set -euo pipefail
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$script_dir/.." && pwd)"
widget_id=io.github.akgn9manager.plasmoid
data_home="${XDG_DATA_HOME:-$HOME/.local/share}"
if ! command -v plasmashell >/dev/null 2>&1 || [[ "$(plasmashell --version)" != 'plasmashell 6.'* ]]; then
  printf '%s\n' 'KDE Plasma 6 is required.' >&2
  exit 1
fi
command -v kpackagetool6 >/dev/null
command -v zip >/dev/null
if ! command -v n9ctrl >/dev/null; then
  printf '%s\n' 'Install N9Ctrl from https://github.com/FosioDev/n9ctrl' >&2
  exit 1
fi
"$repo_root/scripts/package.sh"
install -Dm755 "$repo_root/backend/manager.py" "$data_home/akg-n9-manager/manager.py"
install -Dm644 "$repo_root/backend/system_audio.py" "$data_home/akg-n9-manager/system_audio.py"
install -Dm644 "$repo_root/backend/shortcuts.py" "$data_home/akg-n9-manager/shortcuts.py"
install -Dm644 "$repo_root/backend/app_audio.py" "$data_home/akg-n9-manager/app_audio.py"
install -Dm644 "$repo_root/backend/audio_diagnostics.py" "$data_home/akg-n9-manager/audio_diagnostics.py"
install -Dm644 "$repo_root/backend/environment_backup.py" "$data_home/akg-n9-manager/environment_backup.py"
install -Dm644 "$repo_root/backend/context_detector.py" "$data_home/akg-n9-manager/context_detector.py"
install -Dm644 "$repo_root/backend/context_monitor.py" "$data_home/akg-n9-manager/context_monitor.py"
install -m644 "$repo_root/backend/"{kwin_context.py,kwin-context.js} "$data_home/akg-n9-manager/"
install -m755 "$repo_root/backend/browser_context.py" "$data_home/akg-n9-manager/browser_context.py"
install -d "$data_home/akg-n9-manager/browser"
install -m644 "$repo_root/browser/"{manifest.json,services.json,worker.js} "$data_home/akg-n9-manager/browser/"
install -m755 "$repo_root/scripts/browser-integration.sh" "$data_home/akg-n9-manager/browser-integration.sh"
install -Dm644 "$repo_root/backend/context_automation.py" "$data_home/akg-n9-manager/context_automation.py"
install -Dm644 "$repo_root/package/contents/data/catalog.json" "$data_home/akg-n9-manager/catalog.json"
install -Dm644 "$repo_root/package/contents/data/demo.json" "$data_home/akg-n9-manager/demo.json"
install -Dm644 "$repo_root/package/contents/data/preferences.json" "$data_home/akg-n9-manager/preferences.json"
install -Dm644 "$repo_root/package/contents/data/profiles.json" "$data_home/akg-n9-manager/profiles.json"
install -Dm644 "$repo_root/backend/knotifications/akg-n9-manager.notifyrc" "$data_home/knotifications6/akg-n9-manager.notifyrc"
if kpackagetool6 --type Plasma/Applet --show "$widget_id" >/dev/null 2>&1; then
  kpackagetool6 --type Plasma/Applet --upgrade "$repo_root/akg-n9-manager.plasmoid"
else
  kpackagetool6 --type Plasma/Applet --install "$repo_root/akg-n9-manager.plasmoid"
fi
"$data_home/akg-n9-manager/manager.py" --install-shortcuts
python3 "$repo_root/backend/autoeq.py" "$repo_root/audio/autoeq"
