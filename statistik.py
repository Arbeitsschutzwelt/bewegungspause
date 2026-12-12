"""Tagesstatistik, nur lokal. Schätzung: Die App misst keine Körperhaltung."""
import datetime as dt
import os

from konfig import DATEN_DIR, TATEN, lies_json, schreib_json

DATEI = os.path.join(DATEN_DIR, "statistik.json")
LEER = {"sitzen": 0, "stehen": 0, "bewegen": 0, "stand": 0, "ex": 0,
        "pause": 0, **{f"tat_{t}": 0 for t in TATEN}}


class Statistik:
    def __init__(self, datei=DATEI):
        self.datei = datei
        d = lies_json(datei, {})
        self.tage = {}
        for k, v in (d.items() if isinstance(d, dict) else ()):
            if isinstance(v, dict):
                self.tage[k] = {f: v[f] if isinstance(v.get(f), (int, float)) else 0 for f in LEER}

    def tag(self, datum=None):
        return self.tage.setdefault((datum or dt.date.today()).isoformat(), dict(LEER))

    def zeit(self, art, sekunden):
        self.tag()[art] += sekunden

    def pause(self, art):
        self.tag()[art] += 1

    def gang(self, tat, sekunden):
        """Selbst aufgestanden: Zeit nach Tätigkeit zuordnen."""
        self.zeit(TATEN[tat][1], sekunden)
        self.tag()[f"tat_{tat}"] += 1

    def speichern(self):
        grenze = (dt.date.today() - dt.timedelta(days=365)).isoformat()
        self.tage = {k: v for k, v in sorted(self.tage.items()) if k >= grenze}
        try:
            schreib_json(self.datei, {k: {f: round(x) for f, x in v.items()} for k, v in self.tage.items()})
        except OSError:
            pass  # nächster Versuch in einer Minute

    @staticmethod
    def anteile(tag):
        summe = tag["sitzen"] + tag["stehen"] + tag["bewegen"]
        return {k: (tag[k] / summe if summe else 0) for k in ("sitzen", "stehen", "bewegen")}
