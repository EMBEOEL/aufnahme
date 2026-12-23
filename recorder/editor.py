# Musik-Recorder
# Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.
# Nicht autorisiertes Kopieren, Verändern oder Weiterverbreiten ist untersagt.
"""Bearbeitung von Aufnahmen: Trimmen, Fade-In/Out, Pegel, Tags, Export.

Arbeitet intern mit float64 im Bereich -1..1, gespeichert wird als
16- oder 24-bit-WAV. Tags (Titel, Interpret, ...) werden als ID3 in WAV
und MP3 geschrieben (mutagen). MP3-Export nutzt ffmpeg, falls installiert.
"""

import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

TAG_FIELDS = ["title", "artist", "album", "year", "genre", "comment"]
TAG_LABELS = {
    "title": "Titel", "artist": "Interpret", "album": "Album",
    "year": "Jahr", "genre": "Genre", "comment": "Kommentar",
}


def is_wav(path):
    """Prueft, ob die Datei ein WAV (RIFF-Container) ist."""
    try:
        with open(str(path), "rb") as f:
            return f.read(4) == b"RIFF"
    except OSError:
        return False


def decode_to_wav(src, dest):
    """Dekodiert beliebige Audioformate (z. B. MP3) nach WAV via ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            "ffmpeg wurde nicht gefunden. Bitte ffmpeg installieren "
            "(sudo apt install ffmpeg), um Nicht-WAV-Dateien zu laden.")
    dest = Path(dest)
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-i", str(src), str(dest)],
        check=True,
    )
    if not dest.exists():
        raise RuntimeError(f"Konvertierung fehlgeschlagen: {src}")
    return dest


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
        elif width == 3:
            u = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
            v = u[:, 0] | (u[:, 1] << 8) | (u[:, 2] << 16)
            v = np.where(v & 0x800000, v - (1 << 24), v)
            data = v.astype(np.float64) / 8388608.0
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

    def save_wav(self, path, bit_depth=16):
        peak = float(np.max(np.abs(self.samples))) if self.samples.size else 0.0
        data = self.samples
        if peak > 1.0:
            data = data / peak
        data = np.clip(data, -1.0, 1.0)
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(data.shape[1])
            wf.setframerate(self.samplerate)
            if bit_depth == 24:
                wf.setsampwidth(3)
                ints = (data * 8388607.0).astype(np.int32).reshape(-1)
                low24 = (ints & 0xFFFFFF)
                bytes24 = low24.astype("<i4").view(np.uint8).reshape(-1, 4)[:, :3]
                wf.writeframes(bytes24.tobytes())
            else:
                wf.setsampwidth(2)
                pcm = (data * 32767.0).astype("<i2")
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


def _id3_frames(id3, tags):
    from mutagen.id3 import TIT2, TPE1, TALB, TDRC, TCON, COMM

    classes = {
        "title": TIT2, "artist": TPE1, "album": TALB,
        "year": TDRC, "genre": TCON, "comment": COMM,
    }
    for key, cls in classes.items():
        value = (tags.get(key) or "").strip()
        id3.delall(cls.__name__)
        if value:
            if key == "comment":
                id3.add(COMM(encoding=3, lang="eng", text=value))
            else:
                id3.add(cls(encoding=3, text=value))


def write_tags(path, tags):
    try:
        from mutagen.id3 import ID3, ID3NoHeaderError
        from mutagen.wave import WAVE
    except ImportError:
        raise RuntimeError("Die Bibliothek 'mutagen' ist nicht installiert "
                           "(pip install mutagen).")
    p = str(path)
    if p.lower().endswith(".wav"):
        audio = WAVE(p)
        if audio.tags is None:
            audio.add_tags()
        _id3_frames(audio.tags, tags)
        audio.save()
    else:
        try:
            id3 = ID3(p)
        except ID3NoHeaderError:
            id3 = ID3()
        _id3_frames(id3, tags)
        id3.save(p, v2_version=3)


def read_tags(path):
    tags = {key: "" for key in TAG_FIELDS}
    try:
        from mutagen.id3 import ID3, ID3NoHeaderError
        from mutagen.wave import WAVE
    except ImportError:
        return tags
    p = str(path)
    try:
        if p.lower().endswith(".wav"):
            id3 = WAVE(p).tags
        else:
            id3 = ID3(p)
    except (ID3NoHeaderError, Exception):
        return tags
    if id3 is None:
        return tags
    def _text(frame_key):
        frames = id3.getall(frame_key)
        if not frames:
            return ""
        text = getattr(frames[0], "text", [""])
        return str(text[0]) if text else ""
    tags["title"] = _text("TIT2")
    tags["artist"] = _text("TPE1")
    tags["album"] = _text("TALB")
    tags["year"] = _text("TDRC")
    tags["genre"] = _text("TCON")
    comments = id3.getall("COMM")
    tags["comment"] = str(comments[0].text[0]) if comments and comments[0].text else ""
    return tags
