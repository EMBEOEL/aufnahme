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
- **Hohe Aufnahmequalität:** Standard „Sehr gut“ = 24 bit / 48 kHz (umschaltbar
  auf 16 bit, Abtastraten bis 96 kHz).
- **Aufnahme-Pegel-Regler:** −20 bis +20 dB, wirkt live auf Pegelanzeige,
  Wellenform und die gespeicherte Datei.
- **Geglättete Stille-Erkennung:** kurze leise Passagen im Song lösen keinen
  Stop-Countdown aus.
- **Nach Liedende stoppen:** optional endet die Aufnahme nach jedem Song
  automatisch (eine Datei pro Titel). Ohne diese Option läuft die Überwachung
  weiter und legt pro Titel eine eigene Datei an.
- **Robuste Pegelerkennung:** wiederholte Loopback-Puffer (manche Treiber
  halten bei Stille den letzten Puffer fest) werden als Stille gewertet,
  unskalierte Rohdaten werden automatisch korrigiert, Kanäle können auf
  „Auto“ bleiben. Optional werden Aufnahmen auf −1 dB normalisiert.
- **Dateiverwaltung:** Aufnahmen einzeln löschen (inkl. Datei) oder die
  Liste leeren; Kopfhörer/Lautsprecher erscheinen beim Einstecken nach
  „Aktualisieren“ bzw. spätestens beim Start der Überwachung als eigene
  Loopback-Geräte in der Auswahlliste.
- **Sofort-Aufnahme** per Knopfdruck als Alternative.
- **Pegelanzeige** und Live-Status (Wartet / Aufnahme).
- **Live-Wellenform und Aufnahmezeit** während der Aufnahme (30-Sekunden-
  Ausschnitt in Feinauflösung, sekundengenaue Zeitanzeige, Countdown bis zum
  automatischen Stopp nach Stille).
- **Bearbeitungs-Tab** mit Wellenform-Anzeige:
  - Markieren per Mausklick (linke Taste = Anfang, rechte = Ende) oder
    Felder für Anfang/Ende in Sekunden
  - Auf Markierung zuschneiden
  - Fade-In und Fade-Out (übliche „Ausblenden“-Filter)
  - Normalisieren auf −1 dB, Verstärkung/Dämpfung in dB
  - Zurücksetzen auf das Original
  - Tags (Titel, Interpret, Album, Jahr, Genre, Kommentar) – beim Speichern
    eingeben und jederzeit editierbar; gespeichert als ID3 in WAV und MP3
  - **Tags aus dem Internet:** Im Tag-Dialog per Stichwort über die kostenlose
    [MusicBrainz-API](https://musicbrainz.org) suchen und Treffer übernehmen.
    Schlägt die Suche fehl (kein Internet, kein Treffer), einfach manuell
    eingeben – das Dialogfeld bleibt dafür offen.
  - Speichern als 16/24-bit-WAV, Export als MP3 (benötigt
    [ffmpeg](https://ffmpeg.org))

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

## Problemlösung

**„pip install“ schlägt fehl (externally-managed-environment):**
Aktuelle Distributionen erlauben kein systemweites pip. Virtuelle Umgebung
verwenden:

```bash
sudo apt install -y python3-venv python3-tk     # Debian/Ubuntu
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
./venv/bin/python main.py
./install/install_linux.sh    # nutzt venv automatisch fürs Menü
```

**ImportError: libtk8.6.so / No module named tkinter:**
Tk fehlt – unter Debian/Ubuntu mit `sudo apt install python3-tk` nachrüsten
(Fedora: `sudo dnf install python3-tkinter`, Arch: `sudo pacman -S tk`).

**Pegel immer voll, obwohl kein Ton spielt / konstante Lautstärke:**
Die App erkennt jetzt wiederholte („eingefrorene“) Puffer und wertet sie als
Stille; Kanäle auf „Auto“ lassen. Bleibt das Problem, in `musik-recorder.log`
nachsehen – dort loggt die App alle 5 s Pegel, Peak und Pufferstatus
(„Diagnose“).

**Kann die App mit voller Lautstärke aufnehmen, obwohl System-/Player-Lautstärke auf 0 steht?**
Nein – Loopback nimmt das Signal **nach** der Lautstärkeregelung ab (genau das,
was zu hören ist). Das ist eine Systemeigenschaft. Tipps:
- Player- (z. B. Spotify) und Systemlautstärke auf 100 % lassen, die
  Hör-Lautstärke stattdessen am Kopfhörer/ Verstärker regeln oder in der App
  den Aufnahme-Pegel-Regler nutzen.
- Linux-Fortgeschritten: virtuelles Gerät anlegen
  (`pactl load-module module-null-sink sink_name=aufnahme`), den Player
  dorthin routen (pavucontrol) und in der App den Monitor von „aufnahme“
  wählen – dessen Pegel ist unabhängig von der Hardware-Lautstärke.

**Wo stehen die Diagnose-Zeilen?**
Alle Logs liegen in `~/aufnahme/musik-recorder.log`:

```bash
grep Diagnose ~/aufnahme/musik-recorder.log | tail -8
```

- `UI-Diagnose:` erscheint ~2 s nach jedem App-Start (Sichtbarkeit aller
  Elemente, Bildschirm-/Fenstergröße).
- `Diagnose:` erscheint nur während einer aktiven Aufnahme, alle ~5 s
  (Pegel in dB, Peak, Anzahl eingefrorener Puffer, Status).

**OSError: cannot load library 'libpulse.so':**
Sound-Backend fehlt – Debian/Ubuntu: `sudo apt install libpulse0` bzw.
PipeWire-Pakete nachinstallieren.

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
6. Gespeicherte Dateien erscheinen in der Liste und sind dort bereits
   ausgewählt – sie liegen fertig im Aufnahme-Ordner. Doppelklick oder
   „Auswahl im Editor öffnen“ lädt sie in den Bearbeitungs-Tab; von dort
   geht der Export mit Tag-Dialog („Als WAV speichern“/„Als MP3
   exportieren“).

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
recorder/tags_lookup.py Online-Tag-Suche (MusicBrainz)
assets/icon.ico|.png    App-Icon
install/                Installer für Start-/Anwendungsmenü
```

## Urheberrecht / Copyright

**Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.**
(Die Jahreszahl wird in der Statusleiste der App automatisch aktuell gehalten.)

Diese Anwendung und ihr Quellcode sind urheberrechtlich geschützt. Kopieren,
Verändern, Weiterverbreiten oder öffentliche Zugänglichmachung – ganz oder
auszugsweise – ist ohne ausdrückliche schriftliche Zustimmung des Urhebers
nicht gestattet.
