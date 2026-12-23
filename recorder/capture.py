# Musik-Recorder
# Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.
# Nicht autorisiertes Kopieren, Verändern oder Weiterverbreiten ist untersagt.
"""Loopback-Aufnahme von der Soundkarte.

Aufnahme im Wartezustand: Es wird nur der Pegel ueberwacht. Ueberschreitet
die Musik den Schwellwert, startet die Aufnahme automatisch. Faellt der
Pegel laenger als die Stille-Zeit unter den Schwellwert, stoppt sie wieder
und der Wartezustand wird erneut aktiviert.

Laueft ohne soundcard-Bibliothek nicht, aber der Editor bleibt nutzbar.
"""

import logging
import queue
import threading
import time
from collections import deque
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
    """Gibt (id, name, kanaele) fuer alle Ausgabegeraete mit Loopback zurueck."""
    if not HAS_SOUNDCARD:
        return []
    devices = []
    for mic in sc.all_microphones(include_loopback=True):
        if mic.isloopback:
            try:
                channels = int(mic.channels)
            except Exception:
                channels = 2
            devices.append((mic.id, mic.name, channels))
    return devices


def default_output_id():
    """ID des aktuell Standard-Ausgabegeraets (Lautsprecher/Kopfhoerer)."""
    return default_output()[0]


def default_output():
    """(id, name) des Standard-Ausgabegeraets, sonst (None, None)."""
    if not HAS_SOUNDCARD:
        return None, None
    try:
        speaker = sc.default_speaker()
        return speaker.id, speaker.name
    except Exception:
        return None, None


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

    def start(self, device_id, output_dir, samplerate=48000, channels=0,
              threshold_db=-40.0, silence_seconds=3.0, wait_mode=True,
              bit_depth=24, stop_after_track=False, normalize=False,
              gain_db=0.0):
        if self._thread and self._thread.is_alive():
            self.event_queue.put(("error", "Es laeuft bereits eine Aufnahme."))
            return
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        self._stop.clear()
        self.current_file = None
        args = (device_id, output_dir, int(samplerate), int(channels),
                float(threshold_db), float(silence_seconds), bool(wait_mode),
                int(bit_depth), bool(stop_after_track), bool(normalize),
                float(gain_db))
        self._thread = threading.Thread(target=self._run, args=args, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _emit(self, *payload):
        try:
            self.event_queue.put_nowait(payload)
        except queue.Full:
            pass

    @staticmethod
    def _envelope(mono, width=480):
        """Min/Max-Huelle des Signal-Ausschnitts fuer die Live-Anzeige."""
        width = max(2, int(width))
        n = len(mono)
        if n == 0:
            return [(0.0, 0.0)] * width
        edges = np.linspace(0, n, width + 1).astype(int)
        env = []
        for i in range(width):
            seg = mono[edges[i]:edges[i + 1]]
            if seg.size:
                env.append((float(seg.min()), float(seg.max())))
            else:
                env.append((0.0, 0.0))
        return env

    def _run(self, device_id, output_dir, samplerate, channels,
             threshold_db, silence_seconds, wait_mode, bit_depth,
             stop_after_track, normalize, gain_db):
        try:
            mic = sc.get_microphone(device_id, include_loopback=True)
            if channels <= 0:
                try:
                    channels = max(1, int(mic.channels))
                except Exception:
                    channels = 2
            log = logging.getLogger(__name__)
            log.info("Aufnahme: Geraet='%s', %d Kanaele, %d Hz", mic.name,
                     channels, samplerate)
            state = "waiting" if wait_mode else "recording"
            self._emit("state", state)
            chunks = []
            last_sound = None
            file_path = None
            live_window = deque()
            live_frames = 0
            total_frames = 0
            read_count = 0
            wave_tick = 0
            last_raw = None
            dup_count = 0
            recent_levels = deque(maxlen=5)
            max_live_frames = int(samplerate * 30)

            with mic.recorder(samplerate=samplerate, channels=channels,
                              blocksize=BLOCKSIZE) as rec:
                while not self._stop.is_set():
                    data = rec.record(numframes=BLOCKSIZE * 4)
                    data = np.asarray(data, dtype=np.float64)
                    peak_raw = float(np.max(np.abs(data))) if data.size else 0.0
                    if peak_raw > 4.0:
                        data = data / 32768.0
                    raw = data.tobytes()
                    if raw == last_raw:
                        dup_count += 1
                    else:
                        dup_count = 0
                        last_raw = raw
                    if gain_db:
                        data = data * (10.0 ** (gain_db / 20.0))
                    level = rms_to_db(float(np.sqrt(np.mean(data ** 2))))
                    stale = dup_count >= 20
                    if stale:
                        level = min(level, SILENCE_DB)
                    recent_levels.append(level)
                    smooth_level = max(recent_levels)
                    read_count += 1
                    if read_count % 120 == 0:
                        log.info("Diagnose: level=%.1f dB, peak=%.3f, "
                                 "duplikatpuffer=%d, status=%s",
                                 level, peak_raw, dup_count, state)
                    self._emit("level", float(level))

                    if state == "waiting":
                        if smooth_level > threshold_db:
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
                    mono = data.mean(axis=1)
                    live_window.append(mono)
                    live_frames += len(mono)
                    while live_frames > max_live_frames and live_window:
                        live_frames -= len(live_window[0])
                        live_window.popleft()
                    total_frames += len(data)
                    wave_tick += 1
                    if wave_tick % 6 == 0:
                        remaining = None
                        if last_sound is not None and smooth_level <= threshold_db:
                            remaining = max(0.0, silence_seconds -
                                            (time.monotonic() - last_sound))
                        self._emit("wave", self._envelope(np.concatenate(live_window)),
                                   total_frames / samplerate, remaining)
                    if smooth_level > threshold_db:
                        last_sound = time.monotonic()
                    elif last_sound is not None and \
                            time.monotonic() - last_sound >= silence_seconds:
                        self._save(chunks, samplerate, file_path, bit_depth,
                                   normalize)
                        chunks = []
                        file_path = None
                        self.current_file = None
                        live_window.clear()
                        live_frames = 0
                        if wait_mode:
                            if stop_after_track:
                                state = "idle"
                                self._emit("state", state)
                                break
                            state = "waiting"
                            self._emit("state", state)
                            recent_levels.clear()
                        else:
                            if stop_after_track:
                                state = "idle"
                                self._emit("state", state)
                                break
                            last_sound = None

            if chunks and file_path is not None:
                self._save(chunks, samplerate, file_path, bit_depth, normalize)
                self.current_file = None
            self._emit("state", "idle")
        except Exception as exc:
            self._emit("error", str(exc))
            self._emit("state", "idle")

    def _save(self, chunks, samplerate, file_path, bit_depth=16,
              normalize=False):
        try:
            from .editor import AudioBuffer
            audio = np.concatenate(chunks, axis=0)
            if audio.ndim == 1:
                audio = audio[:, np.newaxis]
            buf = AudioBuffer(audio, samplerate)
            if normalize:
                buf.apply_normalize(-1.0)
            buf.save_wav(str(file_path), bit_depth=bit_depth)
            self._emit("saved", str(file_path))
        except Exception as exc:
            self._emit("error", f"Speichern fehlgeschlagen: {exc}")
