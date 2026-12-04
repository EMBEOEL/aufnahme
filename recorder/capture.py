"""Loopback-Aufnahme von der Soundkarte.

Aufnahme im Wartezustand: Es wird nur der Pegel ueberwacht. Ueberschreitet
die Musik den Schwellwert, startet die Aufnahme automatisch. Faellt der
Pegel laenger als die Stille-Zeit unter den Schwellwert, stoppt sie wieder
und der Wartezustand wird erneut aktiviert.

Laueft ohne soundcard-Bibliothek nicht, aber der Editor bleibt nutzbar.
"""

import queue
import threading
import time
from datetime import datetime
from pathlib import Path

import numpy as np

try:
    import soundcard as sc
    HAS_SOUNDCARD = True
except Exception:
    sc = None
    HAS_SOUNDCARD = False

BLOCKSIZE = 1024
SILENCE_DB = -60.0


def list_output_devices():
    """Gibt (id, name) fuer alle Ausgabegeraete mit Loopback zurueck."""
    if not HAS_SOUNDCARD:
        return []
    devices = []
    for mic in sc.all_microphones(include_loopback=True):
        if mic.isloopback:
            devices.append((mic.id, mic.name))
    return devices


def rms_to_db(rms):
    return 20.0 * np.log10(rms + 1e-10)


class LoopbackRecorder:
    """Nimmt das System-Audio (Loopback) in einem Hintergrund-Thread auf.

    Ereignisse landen als Tupel in event_queue:
      ("state", zustand)      zustand: idle | waiting | recording
      ("level", db)           aktueller Pegel in dBFS
      ("saved", pfad)         Aufnahme fertig gespeichert
      ("error", nachricht)
    """

    def __init__(self, event_queue):
        self.event_queue = event_queue
        self._thread = None
        self._stop = threading.Event()
        self.recording = False
        self.current_file = None

    def start(self, device_id, output_dir, samplerate=48000, channels=2,
              threshold_db=-40.0, silence_seconds=3.0, wait_mode=True,
              bit_depth=24, stop_after_track=False):
        if self._thread and self._thread.is_alive():
            self.event_queue.put(("error", "Es laeuft bereits eine Aufnahme."))
            return
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        self._stop.clear()
        self.current_file = None
        args = (device_id, output_dir, int(samplerate), int(channels),
                float(threshold_db), float(silence_seconds), bool(wait_mode),
                int(bit_depth), bool(stop_after_track))
        self._thread = threading.Thread(target=self._run, args=args, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _emit(self, kind, value):
        try:
            self.event_queue.put_nowait((kind, value))
        except queue.Full:
            pass

    def _run(self, device_id, output_dir, samplerate, channels,
             threshold_db, silence_seconds, wait_mode, bit_depth,
             stop_after_track):
        try:
            mic = sc.get_microphone(device_id, include_loopback=True)
            state = "waiting" if wait_mode else "recording"
            self._emit("state", state)
            chunks = []
            last_sound = None
            file_path = None

            with mic.recorder(samplerate=samplerate, channels=channels,
                              blocksize=BLOCKSIZE) as rec:
                while not self._stop.is_set():
                    data = rec.record(numframes=BLOCKSIZE * 4)
                    data = np.asarray(data, dtype=np.float64)
                    level = rms_to_db(float(np.sqrt(np.mean(data ** 2))))
                    self._emit("level", float(level))

                    if state == "waiting":
                        if level > threshold_db:
                            state = "recording"
                            self._emit("state", "recording")
                            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                            file_path = output_dir / f"Musik_{stamp}.wav"
                            self.current_file = file_path
                            chunks = [data]
                            last_sound = time.monotonic()
                            self._emit("level", float(level))
                        continue

                    chunks.append(data)
                    if level > threshold_db:
                        last_sound = time.monotonic()
                    elif last_sound is not None and \
                            time.monotonic() - last_sound >= silence_seconds:
                        state = "waiting" if wait_mode else "idle"
                        self._emit("state", state)
                        self._save(chunks, samplerate, file_path, bit_depth)
                        chunks = []
                        file_path = None
                        self.current_file = None
                        if stop_after_track:
                            break

            if chunks and file_path is not None:
                self._save(chunks, samplerate, file_path, bit_depth)
                self.current_file = None
            self._emit("state", "idle")
        except Exception as exc:
            self._emit("error", str(exc))
            self._emit("state", "idle")

    def _save(self, chunks, samplerate, file_path, bit_depth=16):
        try:
            from .editor import AudioBuffer
            audio = np.concatenate(chunks, axis=0)
            if audio.ndim == 1:
                audio = audio[:, np.newaxis]
            peak = float(np.max(np.abs(audio))) if audio.size else 0.0
            if peak > 1.0:
                audio = audio / peak
            buf = AudioBuffer(np.clip(audio, -1.0, 1.0), samplerate)
            buf.save_wav(str(file_path), bit_depth=bit_depth)
            self._emit("saved", str(file_path))
        except Exception as exc:
            self._emit("error", f"Speichern fehlgeschlagen: {exc}")
