# Musik-Recorder
# Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.
# Nicht autorisiertes Kopieren, Verändern oder Weiterverbreiten ist untersagt.

"""Einstiegspunkt: python main.py

Schreibt Startfehler nach musik-recorder.log im App-Ordner, damit auch
Menue-Starts (ohne Terminal) nachvollziehbar sind.
"""

import logging
import sys
import traceback
from pathlib import Path

LOG_FILE = Path(__file__).resolve().parent / "musik-recorder.log"


def _setup_logging():
    logging.basicConfig(
        filename=str(LOG_FILE),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )


def _log_crash(exc_type, exc_value, exc_tb):
    logging.error("Absturz beim Start:\n%s",
                  "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
    sys.__stderr__.write("".join(traceback.format_exception(exc_type, exc_value, exc_tb)))


def main():
    _setup_logging()
    sys.excepthook = _log_crash
    try:
        from recorder import __version__ as _v
    except Exception:
        _v = "unbekannt"
    logging.info("Start: Musik-Recorder v%s (Python %s)",
                 _v, sys.version.split()[0])
    try:
        from recorder.gui import run
        run()
    except Exception:
        logging.error("Absturz beim Start:\n%s", traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
