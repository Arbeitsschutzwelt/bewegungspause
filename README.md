# Bewegungspause

Windows-Programm, das an Stehpausen erinnert und kurze Bewegungsübungen mit animierten Grafiken
anleitet. Es läuft im Hintergrund und arbeitet ohne Anmeldung. Internet braucht es nur für Updates.

Ein Angebot von **NAS – Neuweg Arbeitsschutzmedien und Seminare**, Dipl.-Ing. Rüdiger Neuweg, Hain-Gründauer Straße 16,
63584 Gründau, Telefon 06058 / 91780-0, info@neuwegas.de. Die Nutzung ist kostenlos, Einzelheiten stehen in
[LICENSE](LICENSE).

## Installation

**Als .exe:** [Bewegungspause.exe herunterladen](https://github.com/Arbeitsschutzwelt/bewegungspause/releases/latest/download/Bewegungspause.exe),
in einen festen Ordner legen und doppelklicken. Python ist nicht nötig.
Der erste Start kann einige Sekunden dauern.

Die .exe ist nicht signiert. Windows zeigt deshalb beim ersten Start eventuell „Der Computer wurde durch
Windows geschützt“. Wer der Herkunft vertraut, klickt auf **Weitere Informationen → Trotzdem ausführen**.

### Updates

Erlaubst du es beim ersten Start, sucht die App einmal täglich bei GitHub nach einer neuen Version. Dabei wird deine
IP-Adresse an GitHub übertragen. Installiert wird erst nach einem Klick auf **Aktualisieren**. Ändern lässt sich das
unter Einstellungen → Allgemein, von Hand suchen unter Einstellungen → Info. Bis Version 2.5 gibt es diese Funktion
noch nicht, dort muss die neue Datei einmal von Hand geladen werden.

**Aus dem Quelltext** (getestet mit Python 3.15):

```powershell
pip install -r requirements.txt
```
```powershell
pythonw bewegungspause.py
```

## Bedienung

Das grüne Symbol sitzt unten rechts neben der Uhr, eventuell hinter dem Pfeil. Rechtsklick öffnet das
Menü, Linksklick die Einstellungen.

| Menüpunkt | Wirkung |
|---|---|
| Ich verlasse den Arbeitsplatz | misst die Zeit, bis man wieder da ist, und fragt, was man gemacht hat (auch im Widget) |
| Ich arbeite im Stehen | zählt die Zeit als Stehen; nach 20 min Hinweis, sich wieder zu setzen (auch im Widget) |
| Stehpause jetzt / Übung jetzt | öffnet das Fenster sofort |
| 1 Stunde pausieren | keine Erinnerungen für eine Stunde |
| Tagesstatistik | Sitzen, Stehen, Bewegen und erledigte Pausen |
| Einstellungen | Rhythmus, Übungen, Arbeitszeit, Info mit Quellen, Impressum |
| Tracker-Widget | blendet das kleine Fenster mit nächster Pause und Tagesziel ein oder aus |
| Arbeitsplatz einstellen | zeigt Schritt für Schritt, wie Stuhl, Tisch, Tastatur, Bildschirm und Licht einzustellen sind (ASR A6) |
| Selbstcheck Arbeitsplatz | 33 Fragen zum Bildschirmarbeitsplatz; Ergebnis mit „Bitte melden“ und „Selbst beheben“ als PDF |
| Bedienungsanleitung | öffnet `anleitung/anleitung.html` im Browser |

Auf Wunsch spricht die App die Übungen mit (Einstellungen → Übungen). Sie nutzt die deutsche Windows-Stimme oder,
falls vorhanden, Aufnahmen aus dem Ordner `sprache` (siehe `sprache/LIESMICH.md`).

### Arbeitsplatz

Beim ersten Start fragt die App nach dem Arbeitsplatz und öffnet danach die Einstellungen und einmal die Anleitung
„Arbeitsplatz einstellen“. Ändern lässt er sich unter Einstellungen → Rhythmus.

| Arbeitsplatz | Stehpause |
|---|---|
| Höhenverstellbarer Tisch | im Stehen weiterarbeiten, Erinnerung ans Hoch- und Herunterfahren |
| Sitztisch und Stehtisch/Stehpult | zum Stehplatz wechseln |
| Nur Sitztisch | bei den Voreinstellungen höchstens 3 min aufstehen, kein Tagesziel |

Das Tagesziel (120 min Stehen und Bewegen bei 8 h) steht in der Statistik. Liegt man bei „Empfohlen“ mehr
als 10 min zurück, kommt die nächste Stehphase schon nach 25 statt 45 min.

### Voreinstellungen

| Name | Sitzen | Stehen | Bewegen |
|---|---|---|---|
| Empfohlen (ASR A6) | 45 min | 10 min | 5 min |
| 20-8-2 | 20 min | 8 min | 2 min |
| Einsteiger | 55 → 45 min | 3 → 10 min | 2 → 5 min, über 4 Wochen |
| Benutzerdefiniert | eigene Zeiten | | |

Liegen eigene Werte deutlich außerhalb der Empfehlung, erscheint ein Hinweis. Gespeichert wird trotzdem.
Die Herkunft der Werte steht in [QUELLEN.md](QUELLEN.md).

## Daten

Alles liegt lokal in `%APPDATA%\Bewegungspause`: `einstellungen.json`, `statistik.json` (ein Jahr) und
bei Bedarf eine eigene `uebungen.json`. Die Statistik ist eine Schätzung, die App misst keine Körperhaltung.

## Eigene Übungen

Datei `%APPDATA%\Bewegungspause\uebungen.json` anlegen. Sie ergänzt die mitgelieferten Übungen; bei
gleicher `id` ersetzt sie eine. Danach die App neu starten. Fehler meldet sie beim Start.

```json
[
  {
    "id": "arme_heben",
    "name": "Arme heben",
    "region": "Schultern",
    "haltung": "beides",
    "dauer": 30,
    "ziel": "Lockert die Schultern.",
    "schritte": ["Arme seitlich heben.", "Langsam senken, 10 Mal."],
    "atmung": "Heben ein, senken aus.",
    "vorsicht": "Bei Schulterschmerzen auslassen.",
    "ansicht": "vorne",
    "basis": "stehen",
    "betont": ["arme"],
    "phasen": [
      {"text": "Arme unten", "halten": 0.5, "pose": {}},
      {"text": "Arme heben", "halten": 0.8, "pose": {"oa_l": -90, "ua_l": -90, "oa_r": 90, "ua_r": 90}}
    ]
  }
]
```

Pflicht sind `id`, `name`, `haltung` (`sitzen`, `stehen`, `beides`), `dauer` (5 bis 600 Sekunden) und
`schritte`. Ohne `phasen` erscheint die Übung ohne Grafik, sonst sind es 2 bis 4.

- `ablauf` (freiwillig): Zeitplan, nach dem die Figur die Übung vormacht. Ohne ihn läuft eine Schleife.
  `[{"runden": 10, "schritte": [[1, 1, 0.5], [0, 1, 0.5]]}]` heißt: 10 Runden, je Schritt Phase (ab 0 gezählt),
  Sekunden Bewegung, Sekunden Halten. Die Summe muss `dauer` ergeben. Statt der Liste geht auch
  `{"phase": 1, "weg": 1, "halten": 0.5, "text": "…", "pose": {…}}`. `"zaehlen": [0, 1]` legt fest, welche
  Schritte als Wiederholung zählen (`[]` für keine).
- `ansicht`: `vorne`, `seite`, `augen`, `hand`, `handgelenk`
- `basis`: `stehen`, `sitzen`
- `betont`: `kopf`, `hals`, `schultern`, `arme`, `rumpf`, `huefte`, `beine`
- `pose`: nur was von der Grundhaltung abweicht. Winkel in Grad: 0 unten, 90 rechts, 180 oben, -90 links.
  `oa`/`ua` Ober-/Unterarm, `os`/`us` Ober-/Unterschenkel, `fuss`, jeweils `_l` und `_r`; dazu `rumpf`,
  `kopf`, `drehung` und `kopf_drehung`. Alle Werte stehen oben in `figur.py`.

## .exe bauen

```powershell
pip install -r requirements-dev.txt
```
```powershell
python -m pytest tests
```
```powershell
python -m PyInstaller --noconfirm --clean bewegungspause.spec
```

Das Ergebnis liegt in `dist\Bewegungspause.exe`.

## Gesundheitshinweis

Die Übungen sind allgemeine Vorschläge für gesunde Erwachsene und ersetzen keine ärztliche Beratung. Bei
Schmerzen, Schwindel oder Unwohlsein sofort aufhören.

Lizenzen der enthaltenen Komponenten: [LIZENZEN.md](LIZENZEN.md)
