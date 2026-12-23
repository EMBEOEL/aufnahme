# Musik-Recorder
# Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.
# Nicht autorisiertes Kopieren, Verändern oder Weiterverbreiten ist untersagt.
"""Online-Tag-Suche ueber MusicBrainz und iTunes (kostenlos, ohne Schluessel).

Gibt Listen von Tag-Vorschlaegen zurueck: Titel, Interpret, Album, Jahr,
Genre (nur iTunes), Kommentar (immer leer). Fehler (kein Internet,
Rate-Limit) werden bewusst durchgereicht, damit die GUI den manuellen
Eingabeweg anbieten kann.
"""

import json
import urllib.parse
import urllib.request

API_URL = "https://musicbrainz.org/ws/2/recording"
ITUNES_URL = "https://itunes.apple.com/search"
HEADERS = {"User-Agent": "Musik-Recorder/1.0 ( https://github.com/EMBEOEL/aufnahme )"}
TIMEOUT = 10

PROVIDERS = ("iTunes", "MusicBrainz")


def search(query, provider="iTunes", limit=10):
    if provider == "MusicBrainz":
        return search_recordings(query, limit)
    return search_itunes(query, limit)


def search_itunes(query, limit=10):
    params = urllib.parse.urlencode({
        "term": query, "media": "music", "entity": "song",
        "limit": limit, "country": "DE"})
    req = urllib.request.Request(f"{ITUNES_URL}?{params}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    results = []
    for track in data.get("results", []):
        results.append({
            "title": track.get("trackName", "") or "",
            "artist": track.get("artistName", "") or "",
            "album": track.get("collectionName", "") or "",
            "year": str(track.get("releaseDate", ""))[:4],
            "genre": track.get("primaryGenreName", "") or "",
            "comment": "",
        })
    return results


def search_recordings(query, limit=10):
    params = urllib.parse.urlencode({"query": query, "fmt": "json", "limit": limit})
    req = urllib.request.Request(f"{API_URL}?{params}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    results = []
    for rec in data.get("recordings", []):
        artist = _artist_name(rec.get("artist-credit"))
        release = (rec.get("releases") or [{}])[0]
        date = rec.get("first-release-date") or release.get("date") or ""
        results.append({
            "title": rec.get("title", "") or "",
            "artist": artist,
            "album": release.get("title", "") or "",
            "year": str(date)[:4],
            "genre": "",
            "comment": "",
        })
    return results


def _artist_name(credits):
    parts = []
    for entry in credits or []:
        if isinstance(entry, dict):
            name = entry.get("name") or (entry.get("artist") or {}).get("name", "")
            if name:
                parts.append(name)
    return ", ".join(parts)
