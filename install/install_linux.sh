#!/usr/bin/env bash
# Musik-Recorder
# Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.
# Nicht autorisiertes Kopieren, Verändern oder Weiterverbreiten ist untersagt.
# Installiert den Musik-Recorder ins Anwendungsmenue (XDG).
# Aufruf: ./install_linux.sh          (installieren)
#         ./install_linux.sh --remove (entfernen)

set -euo pipefail

APP_ID="musik-recorder"
APP_NAME="Musik-Recorder"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
ICON_DIR="$DATA_HOME/icons/hicolor/256x256/apps"
DESKTOP_DIR="$DATA_HOME/applications"
ICON_SRC="$APP_DIR/assets/icon.png"
ICON_DST="$ICON_DIR/$APP_ID.png"
DESKTOP_DST="$DESKTOP_DIR/$APP_ID.desktop"

if [[ "${1:-}" == "--remove" ]]; then
  rm -f "$ICON_DST" "$DESKTOP_DST"
  update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
  echo "Musik-Recorder aus dem Anwendungsmenue entfernt."
  exit 0
fi

if [[ ! -f "$APP_DIR/main.py" ]]; then
  echo "Fehler: main.py nicht gefunden ($APP_DIR)." >&2
  exit 1
fi

if [[ -x "$APP_DIR/venv/bin/python" ]]; then
  PY="$APP_DIR/venv/bin/python"
else
  PY="/usr/bin/env python3"
fi

mkdir -p "$ICON_DIR" "$DESKTOP_DIR"
cp "$ICON_SRC" "$ICON_DST"

cat > "$DESKTOP_DST" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=$APP_NAME
GenericName=Audio-Aufnahme
Comment=Soundkarten-Aufnahme mit Wartemodus und Editor
Exec=$PY "$APP_DIR/main.py"
Path=$APP_DIR
Icon=$APP_ID
Terminal=false
Categories=AudioVideo;Audio;Recorder;
Keywords=Musik;Aufnahme;Recorder;Loopback;
StartupWMClass=Musik-Recorder
EOF

update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
command -v desktop-file-validate >/dev/null 2>&1 && desktop-file-validate "$DESKTOP_DST" || true

echo "Python:      $PY"
echo "Installiert: $DESKTOP_DST"
echo "Icon:        $ICON_DST"
echo "Der Eintrag erscheint nach dem Naechsten Menue-Start (ggf. neu laden)."
