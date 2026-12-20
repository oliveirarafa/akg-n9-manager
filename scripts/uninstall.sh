#!/usr/bin/env bash
set -euo pipefail
id=io.github.akgn9manager.plasmoid
if kpackagetool6 --type Plasma/Applet --show "$id" >/dev/null 2>&1; then
    kpackagetool6 --type Plasma/Applet --remove "$id"
fi
prefix="${XDG_DATA_HOME:-$HOME/.local/share}/akg-n9-manager"
if [[ $(readlink -- "$HOME/.local/bin/akg-n9-manager" || true) == "$prefix/manager.py" ]]; then
    rm -- "$HOME/.local/bin/akg-n9-manager"
fi
rm -f -- "${XDG_DATA_HOME:-$HOME/.local/share}/applications/io.github.akgn9manager.Shortcuts.desktop" "$prefix/shortcuts.py"
rm -f -- "$prefix/browser/"{manifest.json,services.json,worker.js}
rmdir "$prefix/browser" 2>/dev/null || true
rm -f -- "$prefix/manager.py" "$prefix/system_audio.py" "$prefix/app_audio.py" "$prefix/audio_diagnostics.py" "$prefix/environment_backup.py" "$prefix/context_detector.py" "$prefix/context_monitor.py" "$prefix/kwin_context.py" "$prefix/kwin-context.js" "$prefix/browser_context.py" "$prefix/browser-integration.sh" "$prefix/context_automation.py" "$prefix/catalog.json" "$prefix/demo.json" "$prefix/preferences.json" "$prefix/profiles.json"
rm -f -- "${XDG_DATA_HOME:-$HOME/.local/share}/knotifications6/akg-n9-manager.notifyrc"
rmdir -- "$prefix" 2>/dev/null || true
