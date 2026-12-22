"""Pfade, Einstellungen, Voreinstellungen und fachliche Hinweise."""
import datetime as dt
import json
import os
import sys

APP = "Bewegungspause"
VERSION = "2.10"
IS_WIN = os.name == "nt"
# BEWEGUNGSPAUSE_DATEN lenkt den Datenordner um (Tests)
TEST_DIR = os.environ.get("BEWEGUNGSPAUSE_DATEN")
DATEN_DIR = TEST_DIR or os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP)
CFG_FILE = os.path.join(DATEN_DIR, "einstellungen.json")


def ressource(*teile):
    """Pfad zu mitgelieferten Dateien, auch in der .exe."""
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), *teile)


DEFAULTS = {
    "profil": "asra6", "einsteiger_start": "",
    "arbeitsplatz": "",          # leer = noch nicht gefragt, gilt dann wie "tisch"
    "tagesziel": 120, "nachholen": True,
    "widget": True, "widget_pos": [],
    "sprechen": False,           # Anweisungen zu den Übungen sprechen
    "updates": "",               # "ja"/"nein", leer = noch nicht gefragt
    "updates_zuletzt": "", "updates_aus": "",
    "anleitung_gezeigt": False,  # Anleitung „Arbeitsplatz einstellen“ einmal angeboten
    "selbstcheck_zuletzt": "", "selbstcheck_erinnert": "",
    "stand_on": True, "stand_interval": 45, "stand_duration": 10, "stand_max": 0,
    "ex_on": True, "ex_interval": 45, "ex_max": 0,
    "exercises": {},
    "work_start": "07:00", "work_end": "18:00", "work_days": [0, 1, 2, 3, 4],
    "idle_reset": 5, "snooze": 5, "autostart": False,
}
GRENZEN = {"stand_interval": (1, 240), "stand_duration": (1, 120), "stand_max": (0, 50), "ex_interval": (1, 240),
           "ex_max": (0, 50), "tagesziel": (0, 480), "idle_reset": (1, 60), "snooze": (1, 60)}

ARBEITSPLATZ = {
    "tisch": "Höhenverstellbarer Tisch",
    "pult": "Sitztisch und Stehtisch/Stehpult",
    "sitz": "Nur Sitztisch",
}
# Was man nach dem Aufstehen auswählen kann: (Text, zählt als)
TATEN = {
    "geholt": ("Etwas geholt (Drucker, Schrank …)", "bewegen"),
    "getraenk": ("Getränk geholt oder Toilette", "bewegen"),
    "gang": ("Spaziergang oder Treppe", "bewegen"),
    "gespraech": ("Gespräch oder Telefonat im Stehen", "stehen"),
    "pause": ("Pause im Sitzen (z. B. gegessen)", "pause"),
}
SITZ_AUFSTEHEN = 3       # Minuten Aufstehen ohne Steharbeitsplatz (eigene Festlegung)
NACHHOL_SITZEN = 25      # Sitzdauer in Minuten, wenn das Tagesziel in Rückstand ist (eigene Festlegung)
NACHHOL_SCHWELLE = 10    # Minuten Rückstand, ab denen nachgeholt wird (eigene Festlegung)
ARBEITSTAG = 480         # Minuten, auf die sich das Tagesziel bezieht

# Voreinstellungen: (Sitzen, Stehen, Bewegen) in Minuten
PROFILE = {
    "asra6": {"name": "Empfohlen (ASR A6)", "werte": (45, 10, 5),
              "info": "5 min Bewegung je Stunde nach ASR A6 (Nr. 5.3, Hinweis). Die Stehzeit ist eigene "
                      "Festlegung. Die VBG rät strenger: keine Haltung länger als 20 min am Stück."},
    "20-8-2": {"name": "20-8-2", "werte": (20, 8, 2),
               "info": "Modell nach Hedge (Cornell), ein grober Richtwert. Erfüllt auch die VBG-Empfehlung "
                       "von 2 bis 4 Haltungswechseln je Stunde."},
    "einsteiger": {"name": "Einsteiger", "werte": None,
                   "info": "Steigert Stehen und Bewegen über 4 Wochen bis 45-10-5 (eigene Festlegung)."},
    "eigen": {"name": "Benutzerdefiniert", "werte": None, "info": "Stehpausen und Übungen mit eigenen Zeiten."},
}
EINSTEIGER = [(55, 3, 2), (52, 5, 3), (48, 8, 4), (45, 10, 5)]

QUELLEN = [
    ("ArbStättV, Anhang 6.1", "https://www.gesetze-im-internet.de/arbst_ttv_2004/anhang.html"),
    ("ASR A6 Bildschirmarbeit (07/2024)",
     "https://www.baua.de/DE/Angebote/Regelwerk/ASR/pdf/ASR-A6.pdf?__blob=publicationFile&v=4"),
    ("VBG „Gesundheit im Büro“ (06/2022)",
     "https://cdn.vbg.de/media/b912d41f6d03424387befe7c27afad8b/dld:attachment/Gesundheit_im_Buero.pdf"),
    ("DGUV Regel 115-401 Bürobetriebe (01/2026)",
     "https://publikationen.dguv.de/widgets/pdf/download/article/3338"),
    ("DGUV Information 215-410 (07/2019)", "https://publikationen.dguv.de/widgets/pdf/download/article/409"),
    ("BGN Steharbeit (09/2021)",
     "https://www.bgn.de/praevention-arbeitshilfen/praxishilfen-service/praxishilfen/Ergonomie-konkret-Steharbeit.pdf"),
    ("BGN Arbeitsplatzmatten (09/2021)",
     "https://www.bgn.de/praevention-arbeitshilfen/praxishilfen-service/praxishilfen/"
     "Ergonomie-konkret-Arbeitsplatzmatten.pdf"),
    ("BG BAU Baustein A 023 (07/2021)",
     "https://www.bgbau.de/fileadmin/Medien-Objekte/Medien/Bausteine/a_023/a_023.pdf"),
    ("BAuA „Auf und nieder – immer wieder!“", "https://www.baua.de/DE/Angebote/Publikationen/Praxis/A52"),
    ("IFA Report 4/2014", "https://publikationen.dguv.de/widgets/pdf/download/article/2915"),
    ("Hedge, Cornell: 20-8-2", "https://ergo.human.cornell.edu/CUESitStandPrograms.html"),
    ("UC Berkeley: Sitting and Standing",
     "https://uhs.berkeley.edu/sites/default/files/ucbtips_for_sitting_and_standing.pdf"),
    ("Buckley et al. 2015", "https://pubmed.ncbi.nlm.nih.gov/26034192/"),
]

GESUNDHEIT = ("Die Übungen sind allgemeine Vorschläge für gesunde Erwachsene und ersetzen keine ärztliche Beratung. "
              "Bei Schmerzen, Schwindel oder Unwohlsein sofort aufhören. Bei Erkrankungen, nach Operationen oder in "
              "der Schwangerschaft vorher ärztlich klären.")

IMPRESSUM = [
    ("Anbieter", "Dipl.-Ing. Rüdiger Neuweg\nNAS – Neuweg Arbeitsschutzmedien und Seminare\n"
                 "Hain-Gründauer Straße 16\n63584 Gründau – Mittel-Gründau\n"
                 "Einzelunternehmen, Inhaber: Dipl.-Ing. Rüdiger Neuweg"),
    ("Kontakt", "Telefon: 06058 / 91780-0\nTelefax: 06058 / 91780-15\nE-Mail: info@neuwegas.de"),
    ("Haftung", "Die Inhalte wurden mit größter Sorgfalt erstellt. Für Richtigkeit, Vollständigkeit und Aktualität "
                "übernehmen wir jedoch keine Gewähr. Für verlinkte Seiten ist deren Betreiber verantwortlich."),
    ("Urheberrecht", "Programm, Texte und Grafiken unterliegen dem deutschen Urheberrecht. Ausgenommen sind die unter "
                     "„Lizenzen“ genannten freien Komponenten."),
    ("Datenschutz", "Einstellungen und Statistik bleiben auf diesem Rechner. Nur wenn du die Suche nach Updates "
                    "erlaubst oder anklickst, fragt die App bei GitHub nach; dabei wird deine IP-Adresse übertragen."),
]


def mins(m):
    return dt.timedelta(minutes=m)


def parse_hm(s):
    return dt.datetime.strptime(s.strip(), "%H:%M").time()


def lies_json(pfad, ersatz):
    try:
        with open(pfad, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return ersatz


def schreib_json(pfad, daten):
    """Erst in eine Nebendatei, dann ersetzen: ein Absturz zerstört die alte Datei nicht."""
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    neu = pfad + ".neu"
    with open(neu, "w", encoding="utf-8") as f:
        json.dump(daten, f, indent=2, ensure_ascii=False)
    os.replace(neu, pfad)


def load_cfg(uebungs_ids):
    cfg = json.loads(json.dumps(DEFAULTS))
    alt = lies_json(CFG_FILE, None)
    if isinstance(alt, dict):
        cfg["profil"] = "eigen"  # Einstellungen aus Version 1 bleiben, wie sie waren
        for k, v in alt.items():
            if k in DEFAULTS and _gueltig(k, v):
                cfg[k] = v
        if parse_hm(cfg["work_start"]) >= parse_hm(cfg["work_end"]):
            cfg["work_start"], cfg["work_end"] = DEFAULTS["work_start"], DEFAULTS["work_end"]
    ex = cfg["exercises"]
    cfg["exercises"] = {k: bool(ex.get(k, True)) for k in uebungs_ids}
    if cfg["profil"] == "einsteiger" and not cfg["einsteiger_start"]:
        cfg["einsteiger_start"] = dt.date.today().isoformat()
    return cfg


def _gueltig(k, v):
    if k in GRENZEN:
        lo, hi = GRENZEN[k]
        return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi
    if k == "profil":
        return isinstance(v, str) and v in PROFILE
    if k == "arbeitsplatz":
        return isinstance(v, str) and (v == "" or v in ARBEITSPLATZ)
    if k == "updates":
        return v in ("", "ja", "nein")
    if k == "widget_pos":
        return isinstance(v, list) and len(v) in (0, 2) and all(type(x) is int for x in v)
    if k in ("einsteiger_start", "selbstcheck_zuletzt", "selbstcheck_erinnert"):
        try:
            return v == "" or bool(dt.date.fromisoformat(v))
        except (TypeError, ValueError):
            return False
    if k in ("work_start", "work_end"):
        try:
            return bool(parse_hm(v)) or True
        except (AttributeError, TypeError, ValueError):
            return False
    if k == "work_days":
        return isinstance(v, list) and all(isinstance(x, int) and 0 <= x <= 6 for x in v)
    return isinstance(v, type(DEFAULTS[k]))


def save_cfg(cfg):
    schreib_json(CFG_FILE, cfg)


def rhythmus(cfg, heute=None):
    """(Sitzen, Stehen, Bewegen) der Voreinstellung, None bei Benutzerdefiniert."""
    if cfg["profil"] == "einsteiger":
        r = EINSTEIGER[einsteiger_woche(cfg, heute) - 1]
    else:
        r = PROFILE[cfg["profil"]]["werte"]
    if r and cfg.get("arbeitsplatz") == "sitz":
        r = (r[0], min(r[1], SITZ_AUFSTEHEN), r[2])
    return r


def rueckstand(tag, ziel):
    """Minuten, um die Stehen und Bewegen hinter dem Tagesziel liegen, gemessen an der aktiven Zeit."""
    ist = (tag["stehen"] + tag["bewegen"]) / 60
    aktiv = ist + tag["sitzen"] / 60
    return max(0, ziel * min(1, aktiv / ARBEITSTAG) - ist)


def sitzdauer(cfg, tag):
    """Sitzphase der Voreinstellung; bei Rückstand kürzer, damit zusätzliche Stehphasen entstehen."""
    sitzen = rhythmus(cfg)[0]
    # Einsteiger sollen langsam steigern, ohne Steharbeitsplatz gibt es kein Stehziel
    if (cfg["nachholen"] and cfg["tagesziel"] and cfg["arbeitsplatz"] != "sitz" and cfg["profil"] != "einsteiger"
            and rueckstand(tag, cfg["tagesziel"]) >= NACHHOL_SCHWELLE):
        return min(sitzen, NACHHOL_SITZEN)
    return sitzen


def einsteiger_woche(cfg, heute=None):
    heute = heute or dt.date.today()
    try:
        start = dt.date.fromisoformat(cfg["einsteiger_start"])
    except ValueError:
        start = heute
    return max(1, min(len(EINSTEIGER), (heute - start).days // 7 + 1))


def hinweise(sitzen, stehen, bewegen_je_h, stand_on=True, ex_on=True):
    """Informiert bei Werten deutlich außerhalb der Empfehlung. Blockiert nie."""
    h = []
    if not stand_on and not ex_on:
        return ["Alle Erinnerungen sind aus. Die ArbStättV (Anhang 6.1) verlangt, Bildschirmarbeit regelmäßig "
                "zu unterbrechen."]
    if stand_on and sitzen > 60:
        h.append("Mehr als 60 min Sitzen am Stück. ASR A6 nennt ca. 5 min Erholung je Stunde als bewährt, die VBG "
                 "rät zu höchstens 20 min in einer Haltung.")
    if not stand_on:
        h.append("Ohne Stehpausen fehlt der Wechsel zwischen Sitzen und Stehen (ASR A6, Nr. 6.3.9).")
    if stand_on and stehen > 20:
        h.append("Mehr als 20 min Stehen am Stück. Die VBG rät zu höchstens 20 min in einer Haltung.")
    if not ex_on or bewegen_je_h < 4.5:
        h.append("Weniger als 5 min Bewegung je Stunde. ASR A6 nennt ca. 5 min Erholung je Stunde als bewährt.")
    if stand_on and (stehen / (sitzen + stehen) + (bewegen_je_h / 60 if ex_on else 0)) * 8 > 4:
        h.append("Mehr als 4 h Stehen und Bewegen am Tag, das liegt über dem Zielwert von Buckley u. a. (2015).")
    return h
