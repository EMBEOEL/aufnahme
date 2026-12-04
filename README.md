# Musik-Recorder

Desktop-App (Python/Tkinter) zum Mitschneiden von Musik über die Soundkarte
(System-Audio/Loopback) – z. B. von Spotify, YouTube & Co.

**Hinweis:** Nur für private, nicht-kommerzielle Zwecke verwenden. Das
Mitschneiden kann gegen die Nutzungsbedingungen des jeweiligen Dienstes und
ggf. gegen Urheberrecht verstoßen – bitte die Regeln deines Landes und des
Dienstes beachten.

## Funktionen

- **Aufnahme vom System-Audio (Loopback):** zeichnet genau das auf, was die
  Soundkarte ausgibt – kein Mikrofon nötig.
- **Wartemodus:** Die Überwachung läuft im Hintergrund, aber es wird erst
  aufgenommen, wenn die Musik tatsächlich läuft (Pegel-Schwellwert, einstellbar
  in dB). Nach der einstellbaren Stille-Zeit stoppt die Aufnahme automatisch
  und der Wartezustand wird wieder aktiviert – so entsteht pro Titel eine
  eigene Datei.
- **Sofort-Aufnahme** per Knopfdruck als Alternative.
- **Pegelanzeige** und Live-Status (Wartet / Aufnahme).
- **Bearbeitungs-Tab** mit Wellenform-Anzeige:
  - Markieren per Mausklick (linke Taste = Anfang, rechte = Ende) oder
    Felder für Anfang/Ende in Sekunden
  - Auf Markierung zuschneiden
  - Fade-In und Fade-Out (übliche „Ausblenden“-Filter)
  - Normalisieren auf −1 dB, Verstärkung/Dämpfung in dB
  - Zurücksetzen auf das Original
  - Speichern als WAV, Export als MP3 (benötigt [ffmpeg](https://ffmpeg.org))

## Installation

Python 3.9+ erforderlich.

```bash
pip install -r requirements.txt
python main.py
```

## Aus dem Menü per Icon starten

Die App lässt sich mit einem Menü-Eintrag inklusive Icon starten:

- **Windows:** `install\install_windows.bat` doppelklicken. Das legt eine
  Verknüpfung „Musik-Recorder“ ins Startmenü (mit `pythonw.exe`, also ohne
  Konsolenfenster). Zum Anheften an die Taskleiste: Startmenü öffnen →
  „Musik-Recorder“ suchen → Rechtsklick → **An Taskleiste anheften**.
- **Linux (XDG):** `./install/install_linux.sh` ausführen. Das installiert
  Icon und `.desktop`-Datei nach `~/.local/share`, danach erscheint
  „Musik-Recorder“ im Anwendungsmenü. Entfernen mit
  `./install/install_linux.sh --remove`.

Falls die Abhängigkeiten in einer virtuellen Umgebung liegen, nenne sie
`venv` im Projektordner – das Windows-Skript nutzt dann automatisch
`venv\Scripts\pythonw.exe`.

- **Windows:** Loopback funktioniert out-of-the-box (WASAPI). Wähle im
  Gerät-Feld deinen Lautsprecher/Kopfhörer.
- **Linux:** Das Ausgabegerät muss als Monitor-Quelle sichtbar sein
  (PulseAudio/PipeWire: `pactl load-module module-loopback` bzw. Monitor of
  <Ausgabegerät>).
- **MP3-Export:** ffmpeg installieren und in den PATH legen
  (Windows: `winget install ffmpeg`).

## Bedienung (Wartemodus)

1. Gerät und Speicherordner wählen.
2. „Überwachung starten (Wartemodus)“ klicken – Status zeigt **Wartet auf
   Musik…**, die Pegelanzeige läuft.
3. Musik starten – sobald der Pegel den Schwellwert überschreitet, beginnt die
   Aufnahme automatisch (Status: **AUFNAHME**).
4. Pause/Liedende: Nach der Stille-Zeit ohne Ton stoppt die Aufnahme, die
   Datei `Musik_<Datum>_<Uhrzeit>.wav` wird gespeichert, und die App wartet
   weiter auf den nächsten Titel.
5. „Stop“ beendet die Überwachung komplett.
6. Gespeicherte Dateien erscheinen in der Liste – Doppelklick lädt sie direkt
   in den Bearbeitungs-Tab.

## Updates

Unten rechts in der App sitzt der Button **Update prüfen**. Er vergleicht die
lokale Version mit dem letzten Commit im Repository
(`EMBEOEL/aufnahme`, Branch `main`). Gibt es etwas Neues, lädt die App den
aktuellen Stand per Knopfdruck herunter und ersetzt die App-Dateien
(`main.py`, `recorder/`, `assets/`, `install/`) – Aufnahmen und Einstellungen
bleiben erhalten, danach wird ein Neustart angeboten.

Benötigt wird nur eine Internetverbindung; die Prüfung läuft im Hintergrund,
damit die App nicht blockiert.

## Projektstruktur

```
main.py                 Einstiegspunkt
recorder/capture.py     Loopback-Aufnahme, Wartemodus, Pegel-Automatik
recorder/editor.py      Trimmen, Fades, Normalisieren, WAV/MP3-Export
recorder/gui.py         Tkinter-Oberfläche
recorder/updater.py     Selbst-Update aus dem GitHub-Repo
assets/icon.ico|.png    App-Icon
install/                Installer für Start-/Anwendungsmenü
```
