# Musik-Recorder
# Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.
# Nicht autorisiertes Kopieren, Verändern oder Weiterverbreiten ist untersagt.
"""Selbst-Update aus dem GitHub-Repository.

Der Update-Button prueft, ob im Repo eine neuere Version liegt, und
aktualisiert die App-Dateien bei Bedarf auf einen Klick. Es werden nur
App-Dateien ueberschrieben (main.py, recorder/, assets/, install/ ...);
Aufnahmen und Nutzereinstellungen bleiben unberuehrt.

Nutzt ausschliesslich die Standardbibliothek (urllib/zipfile).
"""

import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO = "EMBEOEL/aufnahme"
BRANCH = "main"
API_COMMIT_URL = f"https://api.github.com/repos/{REPO}/commits/{BRANCH}"
ZIPBALL_URL = f"https://github.com/{REPO}/archive/refs/heads/{BRANCH}.zip"
APP_FILES = ["main.py", "README.md", "requirements.txt", "recorder", "assets", "install"]
REQUEST_TIMEOUT = 20


def app_root():
    return Path(__file__).resolve().parent.parent


def _version_file():
    return app_root() / "version.sha"


def local_sha():
    f = _version_file()
    if f.exists():
        return f.read_text(encoding="utf-8").strip() or None
    git_dir = app_root() / ".git"
    if git_dir.exists():
        try:
            out = subprocess.run(
                ["git", "-C", str(app_root()), "rev-parse", "HEAD"],
                capture_output=True, text=True, check=True, timeout=10,
            )
            return out.stdout.strip() or None
        except Exception:
            return None
    return None


def fetch_remote_info():
    """Liefert {'sha', 'short', 'date'} vom neuesten Commit des Branches."""
    req = urllib.request.Request(
        API_COMMIT_URL, headers={"User-Agent": "Musik-Recorder-Updater"})
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    sha = data.get("sha", "")
    date = ""
    commit = data.get("commit") or {}
    author = commit.get("author") or {}
    raw_date = author.get("date")
    if raw_date:
        try:
            dt = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
            dt = dt.astimezone(timezone.utc).astimezone()
            date = dt.strftime("%d.%m.%Y %H:%M")
        except ValueError:
            date = raw_date
    return {"sha": sha, "short": sha[:7], "date": date}


def update_available():
    remote = fetch_remote_info()
    return remote, local_sha() != remote["sha"]


def download_and_extract(dest_dir):
    """Laedt den Branch als Zip herunter und entpackt ihn. Gibt das
    Wurzelverzeichnis des entpackten Inhalts zurueck."""
    zip_path = dest_dir / "update.zip"
    req = urllib.request.Request(
        ZIPBALL_URL, headers={"User-Agent": "Musik-Recorder-Updater"})
    with urllib.request.urlopen(req, timeout=120) as resp, \
            open(zip_path, "wb") as out:
        shutil.copyfileobj(resp, out)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(dest_dir)
    zip_path.unlink()
    entries = [e for e in dest_dir.iterdir() if e.is_dir()]
    if not entries:
        raise RuntimeError("Heruntergeladenes Archiv ist leer.")
    return entries[0]


def _copy_item(src, dst):
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


def apply_update(remote_sha):
    """Aktualisiert die App-Dateien und schreibt version.sha."""
    root = app_root()
    with tempfile.TemporaryDirectory(prefix="musik-recorder-update-") as tmp:
        extracted = download_and_extract(Path(tmp))
        for name in APP_FILES:
            src = extracted / name
            if src.exists():
                _copy_item(src, root / name)
    _version_file().write_text(remote_sha + "\n", encoding="utf-8")


def restart_command():
    return [sys.executable, str(app_root() / "main.py")]
