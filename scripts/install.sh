#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
id=io.github.akgn9manager.plasmoid
for cmd in plasmashell kpackagetool6 zip msgfmt /usr/bin/python3; do
    command -v "$cmd" >/dev/null || { printf 'Dependência ausente %s\n' "$cmd" >&2; exit 1; }
done
[[ $(plasmashell --version) == 'plasmashell 6.'* ]]
if ! command -v n9ctrl >/dev/null; then
    printf 'N9Ctrl não encontrado no PATH. Consulte https://github.com/FosioDev/n9ctrl\n'
fi
prefix="${XDG_DATA_HOME:-$HOME/.local/share}/akg-n9-manager"
install -d -- "$prefix" "$HOME/.local/bin"
install -m755 backend/manager.py "$prefix/manager.py"
install -m644 backend/system_audio.py "$prefix/system_audio.py"
install -m644 backend/app_audio.py "$prefix/app_audio.py"
install -m644 backend/audio_diagnostics.py "$prefix/audio_diagnostics.py"
install -m644 backend/environment_backup.py "$prefix/environment_backup.py"
install -m644 backend/context_detector.py "$prefix/context_detector.py"
install -m644 backend/context_monitor.py "$prefix/context_monitor.py"
install -m644 backend/context_automation.py "$prefix/context_automation.py"
install -m644 package/contents/data/{catalog,demo,preferences}.json "$prefix/"
install -Dm644 backend/knotifications/akg-n9-manager.notifyrc "${XDG_DATA_HOME:-$HOME/.local/share}/knotifications6/akg-n9-manager.notifyrc"
ln -sfn -- "$prefix/manager.py" "$HOME/.local/bin/akg-n9-manager"
scripts/package.sh
if kpackagetool6 --type Plasma/Applet --show "$id" >/dev/null 2>&1; then
    kpackagetool6 --type Plasma/Applet --upgrade ./akg-n9-manager.plasmoid
else
    kpackagetool6 --type Plasma/Applet --install ./akg-n9-manager.plasmoid
fi
printf '%s\n' 'Adicione AKG N9 Manager pelo seletor de widgets do painel.' \
    'Em caso de erro de acesso USB, consulte docs/SOLUCAO-DE-PROBLEMAS.md.'
python3 "./backend/autoeq.py" "./audio/autoeq"
