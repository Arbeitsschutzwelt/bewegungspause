# Aufnahmen für die Übungsanweisungen

Liegt hier eine WAV-Datei zu einem Satz, spielt die App sie statt der Windows-Stimme ab. Fehlt sie, spricht
Windows. Aufnahmen lassen sich also Satz für Satz nachrüsten.

- Alle Sätze mit Dateinamen: `python sprache.py`
- Format: WAV, Mono, 16 Bit, 22 050 oder 44 100 Hz, ohne lange Pause am Anfang
- Eigene Aufnahmen ohne neuen Bau: in `%APPDATA%\Bewegungspause\sprache` legen, sie gehen den mitgelieferten vor.
- Ändert sich ein Satz in `daten/uebungen.json`, ändert sich auch sein Dateiname.
