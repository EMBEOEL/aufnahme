"""Bearbeitung von Aufnahmen: Trimmen, Fade-In/Out, Pegel, Export.

Arbeitet intern mit float64 im Bereich -1..1, gespeichert wird als
16-bit-WAV. MP3-Export nutzt ffmpeg, falls installiert.
"""

import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np


class AudioBuffer:
    def __init__(self, samples, samplerate):
        self.samples = np.asarray(samples, dtype=np.float64)
        if self.samples.ndim == 1:
            self.samples = self.samples[:, np.newaxis]
        self.samplerate = int(samplerate)

    @classmethod
    def load(cls, path):
        with wave.open(str(path), "rb") as wf:
            channels = wf.getnchannels()
            width = wf.getsampwidth()
            samplerate = wf.getframerate()
            raw = wf.readframes(wf.getnframes())
        if width == 2:
            data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
        elif width == 4:
            data = np.frombuffer(raw, dtype="<i4").astype(np.float64) / 2147483648.0
        elif width == 1:
            data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
        else:
            raise ValueError(f"Nicht unterstuetzte Bitbreite: {width * 8} bit")
        if channels > 1:
            data = data.reshape(-1, channels)
        else:
            data = data[:, np.newaxis]
        return cls(data, samplerate)

    @property
    def duration(self):
        return len(self.samples) / self.samplerate

    @property
    def channels(self):
        return self.samples.shape[1]

    def apply_gain(self, gain_db):
        if gain_db:
            self.samples *= 10.0 ** (gain_db / 20.0)

    def apply_normalize(self, target_db=-1.0):
        peak = float(np.max(np.abs(self.samples))) if self.samples.size else 0.0
        if peak > 0:
            self.apply_gain(target_db - 20.0 * np.log10(peak))

    def apply_fade_in(self, seconds):
        n = min(int(seconds * self.samplerate), len(self.samples))
        if n > 0:
            ramp = np.linspace(0.0, 1.0, n)[:, np.newaxis]
            self.samples[:n] *= ramp

    def apply_fade_out(self, seconds):
        n = min(int(seconds * self.samplerate), len(self.samples))
        if n > 0:
            ramp = np.linspace(1.0, 0.0, n)[:, np.newaxis]
            self.samples[-n:] *= ramp

    def trim_to(self, start_s, end_s):
        start = max(0, int(start_s * self.samplerate))
        end = min(len(self.samples), int(end_s * self.samplerate))
        if end > start:
            self.samples = self.samples[start:end].copy()

    def envelope(self, width):
        """Min/Max-Huelle fuer die Zeichnung: Liste von (min, max) pro Spalte."""
        width = max(2, int(width))
        n = len(self.samples)
        if n == 0:
            return [(0.0, 0.0)] * width
        mono = self.samples.mean(axis=1)
        edges = np.linspace(0, n, width + 1).astype(int)
        env = []
        for i in range(width):
            seg = mono[edges[i]:edges[i + 1]]
            if seg.size:
                env.append((float(seg.min()), float(seg.max())))
            else:
                env.append((0.0, 0.0))
        return env

    def save_wav(self, path):
        peak = float(np.max(np.abs(self.samples))) if self.samples.size else 0.0
        data = self.samples
        if peak > 1.0:
            data = data / peak
        pcm = np.clip(data, -1.0, 1.0)
        pcm = (pcm * 32767.0).astype("<i2")
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(pcm.shape[1])
            wf.setsampwidth(2)
            wf.setframerate(self.samplerate)
            wf.writeframes(pcm.tobytes())

    def save_mp3(self, path, bitrate="192k"):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg wurde nicht gefunden. "
                               "Bitte ffmpeg installieren oder als WAV speichern.")
        with_wav = Path(path).with_suffix(".tmp.wav")
        self.save_wav(with_wav)
        try:
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-i", str(with_wav),
                 "-b:a", bitrate, str(path)],
                check=True,
            )
        finally:
            with_wav.unlink(missing_ok=True)
