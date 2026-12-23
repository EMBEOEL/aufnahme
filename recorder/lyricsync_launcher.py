# Musik-Recorder
# Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.
# Nicht autorisiertes Kopieren, Verändern oder Weiterverbreiten ist untersagt.
"""Startet LyricSync (EMBEOEL/lrc) mit einer Audiodatei.

Findet die installierte LyricSync-GUI in dieser Reihenfolge:
  1. lyricsync-gui im PATH
  2. .venv des Klon-Ordners aus dem Desktop-Starter (lyricsync.desktop)
  3. ~/.local/bin/lyricsync-gui
  4. ~/lrc/.venv/bin/lyricsync-gui

Nur Standardbibliothek – keine neuen Abhaengigkeiten.
"""

import shutil
import subprocess
from pathlib import Path

_DESKTOP = Path.home() / ".local/share/applications/lyricsync.desktop"


def _app_dir_from_desktop():
    try:
        for line in _DESKTOP.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("Exec="):
                for token in line[5:].split():
                    if token.endswith("start.sh"):
                        return Path(token).resolve().parent
    except Exception:
        pass
    return None


def find_launcher():
    """Liefert den Befehl zum Starten der LyricSync-GUI oder None."""
    exe = shutil.which("lyricsync-gui")
    if exe:
        return [exe]
    candidates = []
    app_dir = _app_dir_from_desktop()
    if app_dir:
        candidates.append(app_dir / ".venv" / "bin" / "lyricsync-gui")
    candidates += [
        Path.home() / ".local/bin/lyricsync-gui",
        Path.home() / "lrc/.venv/bin/lyricsync-gui",
    ]
    for cand in candidates:
        if cand.exists():
            return [str(cand)]
    return None


def start_sync(audio_path):
    """Startet LyricSync mit der Audiodatei. Liefert (ok, fehlermeldung)."""
    cmd = find_launcher()
    if not cmd:
        return False, (
            "LyricSync wurde auf diesem Rechner nicht gefunden.\n\n"
            "Installation (einmalig):\n"
            "  git clone https://github.com/EMBEOEL/lrc && cd lrc\n"
            "  bash install.sh\n\n"
            "Danach funktioniert 'Sync starten' automatisch.")
    cmd = cmd + [str(audio_path)]
    try:
        subprocess.Popen(cmd)
        return True, None
    except Exception as exc:
        return False, f"LyricSync konnte nicht gestartet werden:\n{exc}"
