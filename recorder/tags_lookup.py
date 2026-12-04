"""Online-Tag-Suche ueber die MusicBrainz-API (kostenlos, ohne Schluessel).

Gibt eine Liste von Tag-Vorschlaegen zurueck: Titel, Interpret, Album,
Jahr. Genre liefert MusicBrainz fuer Aufnahmen nicht und bleibt leer.
Fehler (kein Internet, Rate-Limit) werden bewusst durchgereicht, damit
die GUI den manuellen Eingabeweg anbieten kann.
"""

import json
import urllib.parse
import urllib.request

API_URL = "https://musicbrainz.org/ws/2/recording"
HEADERS = {"User-Agent": "Musik-Recorder/1.0 ( https://github.com/EMBEOEL/aufnahme )"}
TIMEOUT = 10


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
