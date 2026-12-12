"""Übungen laden und prüfen: mitgeliefert (daten/uebungen.json) plus eigene aus dem Datenordner."""
import json
import os

from konfig import DATEN_DIR, ressource

EIGENE_DATEI = os.path.join(DATEN_DIR, "uebungen.json")
HALTUNG = {"sitzen": "im Sitzen", "stehen": "im Stehen", "beides": "im Sitzen oder Stehen"}


def pruefen(u):
    """Gibt den ersten Fehler eines Eintrags als Text zurück, sonst None."""
    if not isinstance(u, dict):
        return "Eintrag ist kein Objekt"
    for f in ("id", "name"):
        if not isinstance(u.get(f), str) or not u[f].strip():
            return f"Feld „{f}“ fehlt"
    d = u.get("dauer")
    if isinstance(d, bool) or not isinstance(d, int) or not 5 <= d <= 600:
        return "„dauer“ muss eine ganze Zahl von 5 bis 600 (Sekunden) sein"
    if u.get("haltung") not in HALTUNG:
        return "„haltung“ muss sitzen, stehen oder beides sein"
    s = u.get("schritte")
    if not isinstance(s, list) or not s or not all(isinstance(x, str) for x in s):
        return "„schritte“ muss eine Liste mit Texten sein"
    for f in ("region", "ziel", "atmung", "vorsicht", "quelle"):
        if not isinstance(u.get(f, ""), str):
            return f"„{f}“ muss ein Text sein"
    if u.get("phasen"):
        import figur
        try:
            figur.frames(u, 60)
        except Exception as e:
            return f"Grafik („phasen“) fehlerhaft: {e}"
    if u.get("ablauf"):
        import figur
        try:
            figur.zeitplan(u)
        except (KeyError, TypeError, AttributeError) as e:
            return f"Zeitablauf („ablauf“) unvollständig: {e}"
        except ValueError as e:
            return f"Zeitablauf („ablauf“) fehlerhaft: {e}"
    return None


def laden():
    """Liefert ({id: Übung}, [Fehlermeldungen])."""
    alle, fehler = {}, []
    for pfad in (ressource("daten", "uebungen.json"), EIGENE_DATEI):
        if not os.path.exists(pfad):
            continue
        try:
            with open(pfad, encoding="utf-8-sig") as f:
                liste = json.load(f)
            if not isinstance(liste, list):
                raise ValueError("Die Datei muss eine Liste enthalten")
        except (OSError, ValueError) as e:
            fehler.append(f"{os.path.basename(pfad)}: {e}")
            continue
        for n, u in enumerate(liste, 1):
            # mitgelieferte Grafiken prüfen die Tests, das spart Startzeit
            f = pruefen(u) if pfad == EIGENE_DATEI else None
            if f:
                name = u.get("id", n) if isinstance(u, dict) else n
                fehler.append(f"Eigene Übung {name}: {f}")
            else:
                alle[u["id"]] = u
    return alle, fehler
