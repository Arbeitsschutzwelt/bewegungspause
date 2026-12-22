import datetime as dt
import json
import os
import sys
import tempfile
import types

os.environ["BEWEGUNGSPAUSE_DATEN"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

import fenster
import figur
import konfig
import uebungen
from statistik import Statistik

ALLE, FEHLER = uebungen.laden()


@pytest.fixture(autouse=True)
def sauber():
    for f in (konfig.CFG_FILE, uebungen.EIGENE_DATEI):
        if os.path.exists(f):
            os.remove(f)


def schreib(daten, pfad=konfig.CFG_FILE):
    with open(pfad, "w", encoding="utf-8") as f:
        f.write(daten if isinstance(daten, str) else json.dumps(daten))


def test_neuinstallation():
    c = konfig.load_cfg(ALLE)
    assert c["profil"] == "asra6" and konfig.rhythmus(c) == (45, 10, 5)
    assert all(c["exercises"].values())


def test_version1_wird_benutzerdefiniert():
    schreib({"stand_interval": 30, "stand_duration": 5, "ex_interval": 45, "exercises": {"nacken": False}})
    c = konfig.load_cfg(ALLE)
    assert c["profil"] == "eigen" and konfig.rhythmus(c) is None
    assert (c["stand_interval"], c["stand_duration"]) == (30, 5)
    assert c["exercises"]["nacken"] is False and c["exercises"]["kinn"] is True


@pytest.mark.parametrize("k,v", [("work_start", "abc"), ("work_start", None), ("stand_interval", "x"), ("snooze", 0),
                                 ("idle_reset", True), ("work_days", "Mo"), ("profil", "weg"), ("profil", []),
                                 ("exercises", 3), ("work_end", "05:00"), ("einsteiger_start", 5)])
def test_ungueltige_werte_schaden_nicht(k, v):
    schreib({k: v})
    c = konfig.load_cfg(ALLE)
    assert konfig.parse_hm(c["work_start"]) < konfig.parse_hm(c["work_end"])
    assert c[k] == konfig.DEFAULTS[k] or k in ("profil", "exercises")


def test_kaputte_datei():
    schreib("{kaputt")
    assert konfig.load_cfg(ALLE)["profil"] == "asra6"


def test_speichern_und_laden():
    c = konfig.load_cfg(ALLE)
    c.update(profil="20-8-2", snooze=7)
    konfig.save_cfg(c)
    n = konfig.load_cfg(ALLE)
    assert n["profil"] == "20-8-2" and n["snooze"] == 7 and konfig.rhythmus(n) == (20, 8, 2)


def test_einsteiger_steigert():
    c = {"profil": "einsteiger", "einsteiger_start": "2026-01-05"}
    tage = [konfig.rhythmus(c, dt.date(2026, 1, 5) + dt.timedelta(days=d)) for d in (0, 6, 7, 14, 21, 200)]
    assert tage == [(55, 3, 2), (55, 3, 2), (52, 5, 3), (48, 8, 4), (45, 10, 5), (45, 10, 5)]


def test_hinweise():
    assert konfig.hinweise(45, 10, 5) == []
    assert "60 min" in konfig.hinweise(90, 10, 5)[0]
    assert any("20 min Stehen" in x for x in konfig.hinweise(45, 40, 5))
    assert any("5 min Bewegung" in x for x in konfig.hinweise(45, 10, 1))
    assert any("4 h" in x for x in konfig.hinweise(10, 20, 5))
    assert len(konfig.hinweise(45, 10, 5, False, False)) == 1


def test_uebungen_vollstaendig():
    assert FEHLER == [] and len(ALLE) >= 18
    assert {u["region"] for u in ALLE.values()} == {"Nacken", "Schultern", "Rücken", "Hüfte", "Beine", "Augen", "Hände"}
    for u in ALLE.values():
        assert uebungen.pruefen(u) is None, u["id"]
        assert 2 <= len(u["schritte"]) <= 3 and 2 <= len(u["phasen"]) <= 4
        assert all(u[f] for f in ("ziel", "atmung", "vorsicht"))


@pytest.mark.parametrize("k", ALLE)
def test_animation(k):
    fr = figur.frames(ALLE[k], 80)
    assert len(fr) >= 20 and all(b.size == (80, 80) for b, _, _ in fr)
    assert len({b.tobytes() for b, _, _ in fr}) > 5


def test_eigene_uebungen():
    schreib([{"id": "meine", "name": "Meine", "dauer": 20, "haltung": "beides", "schritte": ["Tu was"]},
             {"id": "nacken", "name": "Neu", "dauer": 10, "haltung": "beides", "schritte": ["x"]},
             {"id": "kaputt", "name": "Kaputt", "dauer": "lang", "haltung": "beides", "schritte": ["x"]},
             {"id": "pose", "name": "P", "dauer": 20, "haltung": "beides", "schritte": ["x"],
              "phasen": [{"pose": {"xx": 1}}, {}]}, 7], uebungen.EIGENE_DATEI)
    alle, fehler = uebungen.laden()
    assert alle["meine"]["name"] == "Meine" and alle["nacken"]["name"] == "Neu"
    assert len(fehler) == 3 and "kaputt" not in alle


def test_tipps():
    t = konfig.lies_json(konfig.ressource("daten", "tipps.json"), [])
    assert len(t) >= 5 and all(x["text"] and x["quelle"] for x in t)


def test_statistik(tmp_path):
    p = str(tmp_path / "s.json")
    s = Statistik(p)
    s.zeit("sitzen", 60), s.zeit("stehen", 30), s.zeit("bewegen", 10), s.pause("stand")
    s.speichern()
    t = Statistik(p).tag()
    assert t["stand"] == 1 and Statistik.anteile(t)["sitzen"] == .6
    assert Statistik.anteile(s.tag(dt.date(2000, 1, 1)))["sitzen"] == 0


def test_unbeantwortetes_fenster_schliesst_bei_abwesenheit(monkeypatch):
    import types
    import bewegungspause as b
    app = b.App.__new__(b.App)
    app.cfg = konfig.load_cfg(ALLE)
    app.uebungen, app.ticks, app.letzter_tick, app.paused_until, app.next = ALLE, 0, None, None, {}
    app.stat = Statistik(os.path.join(konfig.DATEN_DIR, "x.json"))
    zu = []
    app.gang = app.stehen_seit = None
    app.popup = types.SimpleNamespace(laeuft=False, fertig=False, kind="stand", zerstoeren=lambda: zu.append(1))
    monkeypatch.setattr(b, "idle_seconds", lambda: 10)
    app.check()
    assert app.popup and not zu
    monkeypatch.setattr(b, "idle_seconds", lambda: 3600)
    app.check()
    assert app.popup is None and zu


def test_arbeitsplatz():
    c = konfig.load_cfg(ALLE)
    assert c["arbeitsplatz"] == ""
    for p, soll in (("tisch", (45, 10, 5)), ("pult", (45, 10, 5)), ("sitz", (45, 3, 5))):
        c["arbeitsplatz"] = p
        assert konfig.rhythmus(c) == soll
    konfig.save_cfg(c)
    assert konfig.load_cfg(ALLE)["arbeitsplatz"] == "sitz"
    schreib({"arbeitsplatz": "sofa"})
    assert konfig.load_cfg(ALLE)["arbeitsplatz"] == ""


def test_tipps_passen_zum_arbeitsplatz():
    t = konfig.lies_json(konfig.ressource("daten", "tipps.json"), [])
    for p in konfig.ARBEITSPLATZ:
        assert len([x for x in t if p in x.get("platz", konfig.ARBEITSPLATZ)]) >= 3
    sitz = " ".join(x["text"] for x in t if "sitz" in x.get("platz", konfig.ARBEITSPLATZ))
    assert "Tisch" not in sitz and "matte" not in sitz


def test_rueckstand():
    tag = lambda s, st, b: {"sitzen": s * 60, "stehen": st * 60, "bewegen": b * 60}
    assert konfig.rueckstand(tag(45, 10, 5), 120) == 0          # im Plan
    assert konfig.rueckstand(tag(60, 0, 0), 120) == 15          # eine Stunde nur gesessen
    assert konfig.rueckstand(tag(900, 60, 60), 120) == 0        # Ziel erreicht
    assert konfig.rueckstand(tag(0, 0, 0), 120) == 0


def test_nachholen_verkuerzt_nur_das_sitzen():
    c = {**konfig.load_cfg(ALLE), "arbeitsplatz": "tisch"}
    hinten = {"sitzen": 7200, "stehen": 0, "bewegen": 0}
    assert konfig.sitzdauer(c, {"sitzen": 0, "stehen": 0, "bewegen": 0}) == 45
    assert konfig.sitzdauer(c, hinten) == 25 and konfig.rhythmus(c)[1] <= 20
    for k, v, soll in (("nachholen", False, 45), ("tagesziel", 0, 45), ("arbeitsplatz", "sitz", 45),
                       ("profil", "einsteiger", 55), ("profil", "20-8-2", 20)):
        assert konfig.sitzdauer({**c, k: v}, hinten) == soll, k


def app_attrappe(**cfg):
    from types import SimpleNamespace
    from bewegungspause import App
    a = App.__new__(App)
    a.cfg = {**konfig.load_cfg(ALLE), "work_days": list(range(7)), "work_start": "00:00", "work_end": "23:59", **cfg}
    a.gang = a.stehen_seit = a.steh_hinweis = a.steh_fenster = None
    a.nach_stehpause = False
    a.uebungen, a.paused_until, a.next, a.schritt = ALLE, None, {}, "stand"
    tag = {"sitzen": 0, "stehen": 0, "bewegen": 0, "stand": 0, "ex": 0}
    a.stat = SimpleNamespace(tag=lambda: tag)
    a.in_work_time = lambda: True
    return a, tag


def test_widget_zeilen():
    import widget
    a, tag = app_attrappe()
    now = dt.datetime.now()
    a.reset_timers(now)
    assert widget.zeilen(a, now) == ("Stehpause in 45 min", "0 von 120 min Stehen/Bewegen", "0 Stehpausen · 0 Übungspausen")
    tag.update(stehen=1500, bewegen=600, stand=1, ex=1)
    assert widget.zeilen(a, now)[1:] == ("35 von 120 min Stehen/Bewegen", "1 Stehpause · 1 Übungspause")
    assert widget.zeilen(a, now + dt.timedelta(hours=2))[0] == "Stehpause jetzt"
    a.cfg["arbeitsplatz"] = "sitz"
    assert widget.zeilen(a, now)[1] == "35 min auf den Beinen"
    a.paused_until = now + dt.timedelta(hours=1)
    assert widget.zeilen(a, now)[0].startswith("Pausiert bis")
    a.paused_until = None
    a.cfg.update(stand_on=False, ex_on=False)
    assert widget.zeilen(a, now)[0] == "Keine Pause geplant"


def test_naechste_erinnerung_benutzerdefiniert():
    a, tag = app_attrappe(profil="eigen", stand_interval=40, ex_interval=20, ex_max=1)
    a.reset_timers(dt.datetime.now())
    assert a.naechste_erinnerung()[0] == "ex"
    tag["ex"] = 1                       # Tageslimit erreicht
    assert a.naechste_erinnerung()[0] == "stand"


def test_widget_ring():
    import widget
    assert widget.anteile({"stehen": 3600, "bewegen": 1800}, 120) == (0.5, 0.25)
    assert widget.anteile({"stehen": 7200, "bewegen": 3600}, 120) == (1, 0)
    assert widget.anteile({"stehen": 60, "bewegen": 60}, 0) == (0, 0)
    assert widget.ring(58, 0.5, 0.25).size == (58, 58)


def test_widget_position():
    for pos, soll in (([10, 20], [10, 20]), ([1], []), (["a", 2], []), ([True, 2], [])):
        schreib({"widget_pos": pos})
        assert konfig.load_cfg(ALLE)["widget_pos"] == soll


def test_impressum_und_anleitung():
    html = open(konfig.ressource("anleitung", "anleitung.html"), encoding="utf-8").read()
    for _, text in konfig.IMPRESSUM[:2]:
        for zeile in text.split("\n"):
            assert zeile in html
    import re
    for bild in re.findall(r'src="([^"]+)"', html):
        assert os.path.exists(konfig.ressource("anleitung", bild)), bild
    for p in konfig.PROFILE.values():
        assert p["name"] in html
    assert os.path.exists(konfig.ressource("daten", "nas-logo.png"))


# Vorgaben aus den Übungstexten: (Wiederholungen, längste Haltezeit)
VORGABEN = {"nacken": (None, 15), "kopfdrehen": (5, None), "kinn": (8, 3), "schulter": (5, None), "brust": (None, 20),
            "aufrichten": (8, None), "strecken": (10, None), "rumpf": (10, None), "sitzdrehung": (4, 5),
            "seitbeuge": (None, 15), "huefte": (None, 20), "beinheben": (10, None), "kniebeuge": (10, None),
            "waden": (15, None), "beinstrecken": (8, 3), "aufstehen": (8, None), "wandliege": (10, None),
            "handgelenk": (None, 15), "finger": (10, None), "blick": (5, None)}


@pytest.mark.parametrize("k", ALLE)
def test_zeitplan(k):
    u = ALLE[k]
    plan = figur.zeitplan(u)
    assert plan[-1]["bis"] == pytest.approx(u["dauer"])
    runden, halten = VORGABEN.get(k, (None, None))
    if runden:
        assert max(s["gesamt"] for s in plan) == runden == max(s["zahl"] for s in plan)
        assert f"{runden} Mal" in " ".join(u["schritte"]) or f"{runden} Runden" in " ".join(u["schritte"])
    if halten:
        assert max(s["halten"] for s in plan) == halten and f"{halten} Sekunden" in " ".join(u["schritte"])
    for s in plan:
        assert figur.stand(plan, s["bis"] - .001)[0] == (s["nach"] if s["halten"] else figur.stand(plan, s["bis"] - .001)[0])
        assert figur.stand(plan, s["ab"])[2] is s
    for t in range(u["dauer"] + 1):
        assert figur.bild(u, figur.stand(plan, t)[0], 40).size == (40, 40)


def test_stand_text():
    plan = figur.zeitplan(ALLE["nacken"])
    assert figur.stand(plan, 1)[1] == "Zu einer Seite neigen"          # Bewegung
    assert figur.stand(plan, 2)[1] == "Zu einer Seite neigen · noch 15 s"
    assert figur.stand(plan, 16.5)[1].endswith("noch 1 s")
    assert figur.stand(plan, 25)[0]["kopf"] == 26
    assert figur.stand(figur.zeitplan(ALLE["kniebeuge"]), 10)[1] == "Knie beugen · 3 von 10"
    assert figur.stand(plan, 999)[0] == plan[-1]["nach"]


def test_eigener_ablauf_wird_geprueft():
    u = {"id": "a", "name": "A", "dauer": 10, "haltung": "beides", "schritte": ["x"], "phasen": [{"text": "1"}, {"text": "2"}]}
    gut = {**u, "ablauf": [{"runden": 2, "schritte": [[0, 1, 1], [1, 1, 2]]}]}
    assert uebungen.pruefen(u) is None and uebungen.pruefen(gut) is None
    for kaputt in ([{"schritte": [[0, 1, 1]]}], [{"schritte": [[5, 1, 9]]}], [{"schritte": [[0, 1]]}], "x", [7],
                   [{"runden": 0, "schritte": [[0, 5, 5]]}], [{"schritte": [[0, -1, 11]]}]):
        assert "ablauf" in uebungen.pruefen({**u, "ablauf": kaputt}), kaputt


def test_aufstehen(tmp_path):
    import aufstehen
    from types import SimpleNamespace
    import widget
    a, _ = app_attrappe()
    a.stat, a.popup, a.icon = Statistik(str(tmp_path / "s.json")), None, SimpleNamespace(update_menu=lambda: 0)
    t0 = dt.datetime.combine(dt.date.today(), dt.time(10))
    a.jetzt = lambda: t0
    a.reset_timers(t0 - dt.timedelta(minutes=30))
    a.gang_umschalten()
    g, gefragt = a.gang, []
    g.frage = gefragt.append
    assert widget.zeilen(a, t0 + dt.timedelta(minutes=4))[0] == "Unterwegs seit 4 min"
    g.pruefe(t0 + dt.timedelta(seconds=10), 1)        # noch am Platz
    g.pruefe(t0 + dt.timedelta(seconds=60), 45)       # weg
    assert not gefragt
    g.pruefe(t0 + dt.timedelta(seconds=90), 2)        # wieder da
    assert gefragt == [t0 + dt.timedelta(seconds=88)]
    alt = a.next["zyklus"]
    a.gang_fertig("geholt", 88)
    assert a.gang is None and a.next["zyklus"] == alt  # kurzer Gang: Sitzzeit läuft weiter
    a.gang_umschalten()
    a.gang_fertig("gespraech", 300)
    assert a.next["zyklus"] == t0 + dt.timedelta(minutes=45)
    a.gang_fertig("pause", 1800)
    tag = a.stat.tag()
    assert (tag["bewegen"], tag["stehen"], tag["pause"], tag["sitzen"]) == (88, 300, 1800, 0)
    assert tag["tat_geholt"] == tag["tat_gespraech"] == tag["tat_pause"] == 1
    neu = Statistik(str(tmp_path / "s.json")).tag()
    assert neu["tat_pause"] == 1 and neu["pause"] == 1800
    assert sum(Statistik.anteile(tag).values()) == pytest.approx(1)


def test_aufstehen_ueber_nacht():
    import aufstehen
    a, _ = app_attrappe()
    t0 = dt.datetime(2026, 12, 11, 17)
    a.gang = aufstehen.Aufstehen(a, t0)
    a.gang.pruefe(t0 + dt.timedelta(hours=15), 0)
    assert a.gang is None


def test_alte_statistik_bleibt_lesbar(tmp_path):
    p = tmp_path / "s.json"
    schreib({dt.date.today().isoformat(): {"sitzen": 60, "stehen": 5, "bewegen": 1, "stand": 1, "ex": 0}}, str(p))
    tag = Statistik(str(p)).tag()
    assert tag["sitzen"] == 60 and tag["tat_geholt"] == 0


# ----- Updates -----
import hashlib
import io
import urllib.error

import aktualisierung as akt

INHALT = b"neue Programmdatei" * 1000


def netz(monkeypatch, antworten):
    """Ersetzt das Netz; liefert die Liste der aufgerufenen Adressen."""
    auf = []

    def urlopen(req, timeout):
        auf.append(req.full_url)
        a = antworten[len(auf) - 1]
        if isinstance(a, Exception):
            raise a
        daten, ziel = a if isinstance(a, tuple) else (a, req.full_url)
        r = io.BytesIO(daten)
        r.geturl = lambda: ziel
        return r
    monkeypatch.setattr(akt.urllib.request, "urlopen", urlopen)
    return auf


def release(**kw):
    datei = {"name": "Bewegungspause.exe", "size": len(INHALT), "browser_download_url": akt.DOWNLOAD + "v9.1/Bewegungspause.exe",
             "digest": "sha256:" + hashlib.sha256(INHALT).hexdigest(), **kw}
    return json.dumps({"tag_name": "v9.1", "body": "Neu", "assets": [datei]}).encode()


def test_versionsvergleich():
    for a, b, soll in (("2.10", "2.9", True), ("v2.6.1", "2.6", True), ("2.6.0", "2.6", False), ("2.5", "2.6", False),
                       ("3", "2.99", True)):
        assert akt.ist_neuer(a, b) is soll, (a, b)
    with pytest.raises(akt.UpdateFehler):
        akt.ist_neuer("neu; rm")


def test_update_laden(monkeypatch, tmp_path):
    netz(monkeypatch, [release(), INHALT])
    ziel = str(tmp_path / "neu.exe")
    neu = akt.hole_version()
    akt.lade(neu, ziel)
    assert neu["version"] == "9.1" and open(ziel, "rb").read() == INHALT


@pytest.mark.parametrize("fehler", [
    {"digest": "sha256:" + "0" * 64}, {"digest": None}, {"size": len(INHALT) + 5}, {"size": 10}, {"size": 10**10},
    {"browser_download_url": "https://github.com/fremd/bewegungspause/releases/download/x.exe"},
    {"browser_download_url": "http://github.com/Arbeitsschutzwelt/bewegungspause/releases/download/x.exe"}])
def test_update_lehnt_falsche_dateien_ab(monkeypatch, tmp_path, fehler):
    netz(monkeypatch, [release(**fehler), INHALT])
    ziel = tmp_path / "neu.exe"
    with pytest.raises(akt.UpdateFehler):
        akt.lade(akt.hole_version(), str(ziel))
    assert not ziel.exists()


def test_update_netzfehler(monkeypatch, tmp_path):
    netz(monkeypatch, [urllib.error.URLError("offline")])
    with pytest.raises(akt.UpdateFehler, match="nicht erreichbar"):
        akt.hole_version()
    netz(monkeypatch, [urllib.error.HTTPError("x", 404, "", {}, None)])
    assert akt.hole_version() is None
    for kaputt in (b"<html>", b"{}", b"[]"):
        netz(monkeypatch, [kaputt])
        with pytest.raises(akt.UpdateFehler):
            akt.hole_version()
    auf = netz(monkeypatch, [release(), (INHALT, "http://unsicher/x.exe")])
    with pytest.raises(akt.UpdateFehler, match="Weiterleitung"):
        akt.lade(akt.hole_version(), str(tmp_path / "a.exe"))
    assert len(auf) == 2


def test_update_tauschen(tmp_path):
    exe, neu, alt = akt.pfade(str(tmp_path / "Bewegungspause.exe"))
    open(exe, "w").write("alt"), open(neu, "w").write("neu")
    rufe = []
    akt.tausche(lambda b, env: rufe.append((b, env["PYINSTALLER_RESET_ENVIRONMENT"])), exe)
    assert rufe == [([exe, "--nach-update"], "1")] and open(exe).read() == "neu" and open(alt).read() == "alt"
    open(neu, "w").write("kaputt")

    def scheitert(*a, **k):
        raise OSError
    with pytest.raises(akt.UpdateFehler):
        akt.tausche(scheitert, exe)
    assert open(exe).read() == "neu" and not os.path.exists(alt)      # vorige Version wieder da


def test_update_nur_mit_zustimmung():
    a, _ = app_attrappe()
    a.popup = a.gang = a.settings_win = None
    a.sichere_cfg = lambda: None
    u = akt.Aktualisierung(a)
    suchen, gezeigt = [], []
    u.suche, u.zeige = lambda: suchen.append(1), lambda: gezeigt.append(u.neu)
    spaeter = dt.datetime.now() + dt.timedelta(minutes=5)
    for antwort in ("", "nein"):
        a.cfg["updates"] = antwort
        u.takt(spaeter)
    assert not suchen
    a.cfg["updates"] = "ja"
    u.takt(spaeter), u.takt(spaeter)
    assert suchen == [1]                                              # nicht in jeder Sekunde
    neu = {"version": "9.1"}
    u.gefunden(neu, None, False)
    a.gang = object()
    u.takt(spaeter)
    assert not gezeigt                                                # unterwegs nicht stören
    a.gang = None
    u.takt(spaeter)
    assert gezeigt == [neu]
    u.neu, a.cfg["updates_aus"] = None, "9.1"
    u.gefunden(neu, None, False)
    assert u.neu is None
    u.takt(spaeter + dt.timedelta(hours=2))
    assert suchen == [1]                                              # heute schon gesucht


def test_selbsttest_prueft_version():
    import bewegungspause
    assert bewegungspause.selbsttest(konfig.VERSION) == 0 and bewegungspause.selbsttest("0.1") == 1


# ----- Sprache -----
import sprache


def test_sprache_dateinamen_und_saetze():
    assert sprache.dateiname("Hände nach hinten, Brust öffnen!") == "haende-nach-hinten-brust-oeffnen.wav"
    assert sprache.sprechtext("In die Ferne schauen (20-20-20)") == "In die Ferne schauen"
    s = sprache.saetze(ALLE.values())
    assert len(s) == len(set(s)) and sprache.NOCH in s and "2" in s and sprache.FERTIG in s
    assert not any("(" in x for x in s)


def test_sprache_ansage():
    def schritt(text, dauer, zahl=0, gesamt=0, start=False):
        return {"text": text, "weg": 0, "halten": dauer, "zahl": zahl, "gesamt": gesamt, "start": start}
    g = set()
    a = schritt("Rund machen", 2.5, 1, 8, True)
    b = schritt("Aufrichten", 2.5, 1, 8)
    kurz = schritt("Mitte", 0.5, 1, 8)
    assert sprache.ansage(None, a, g) == "Rund machen" and sprache.ansage(a, b, g) == "Aufrichten"
    assert sprache.ansage(b, kurz, g) is None                         # zu kurz und nicht am Anfang
    assert sprache.ansage(kurz, schritt("Rund machen", 2.5, 2, 8), g) == "2"
    assert sprache.ansage(a, b, g) == "Aufrichten"                    # lang genug für jede Runde
    assert sprache.ansage(b, schritt("Faust", 1, 2, 8), g) is None
    assert sprache.ansage(b, schritt("Faust", 1, 2, 8, True), g) == "Faust"


def test_sprache_aufnahme_geht_vor(tmp_path, monkeypatch):
    monkeypatch.setattr(sprache, "DATEN_DIR", str(tmp_path))
    assert sprache.aufnahme("Mitte") is None
    (tmp_path / "sprache").mkdir()
    (tmp_path / "sprache" / "mitte.wav").write_bytes(b"RIFF")
    assert sprache.aufnahme("Mitte") == str(tmp_path / "sprache" / "mitte.wav")


def test_sprache_nur_wenn_eingeschaltet(monkeypatch):
    import fenster
    gesagt = []
    monkeypatch.setattr(fenster.stimme, "sprich", lambda t: gesagt.append(t) or True)
    h = fenster.Hinweis.__new__(fenster.Hinweis)
    h.app, _ = app_attrappe(sprechen=False)
    assert not h.sage("Mitte") and not gesagt
    h.app.cfg["sprechen"] = True
    assert h.sage("Mitte") and gesagt == ["Mitte"] and not h.sage(None)


def test_probelauf_versucht_zweimal(monkeypatch, tmp_path):
    datei = tmp_path / "neu.exe"
    datei.write_bytes(b"x")
    ergebnisse = [1, 0]
    monkeypatch.setattr(akt.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": ergebnisse.pop(0)}))
    akt.probelauf(str(datei), "9.1", pause=0)
    assert datei.exists() and not ergebnisse
    ergebnisse[:] = [1, 1]
    with pytest.raises(akt.UpdateFehler):
        akt.probelauf(str(datei), "9.1", pause=0)
    assert not datei.exists()


# ----- Haltung und Arbeiten im Stehen -----
def test_uebung_passt_zur_haltung():
    a, _ = app_attrappe()
    haltung = lambda: {ALLE[k]["haltung"] for k in a.uebungs_pool()}
    assert a.haltung() == "sitzen" and haltung() == {"sitzen", "beides"}
    a.nach_stehpause = True
    assert haltung() == {"stehen", "beides"}
    a.nach_stehpause, a.stehen_seit = False, dt.datetime.now()
    assert haltung() == {"stehen", "beides"}
    a.cfg["exercises"] = {k: ALLE[k]["haltung"] == "sitzen" for k in ALLE}   # keine passt: alle eingeschalteten
    assert haltung() == {"sitzen"}


def test_im_stehen_arbeiten(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import widget
    a, _ = app_attrappe()
    a.stat, a.popup, a.icon = Statistik(str(tmp_path / "s.json")), None, SimpleNamespace(update_menu=lambda: 0)
    t0 = dt.datetime.combine(dt.date.today(), dt.time(10))
    a.jetzt = lambda: t0
    a.is_paused = lambda: False
    gezeigt = []
    a.zeige_steh_hinweis = gezeigt.append
    a.reset_timers(t0 - dt.timedelta(minutes=30))
    a.stehen_umschalten()
    assert a.stehen_seit == t0 and widget.zeilen(a, t0 + dt.timedelta(minutes=7))[0] == "Im Stehen seit 7 min"
    a.letzter_tick = t0
    a.zaehle_zeit(t0 + dt.timedelta(seconds=3), False)
    assert a.stat.tag()["stehen"] == 3 and a.stat.tag()["sitzen"] == 0
    import bewegungspause
    monkeypatch.setattr(bewegungspause, "idle_seconds", lambda: 0)
    a.ticks, a.letzter_tick = 1, None
    a.steh_hinweis = dt.datetime.now() + dt.timedelta(minutes=10)
    a.check()                                                   # noch keine 20 min
    a.steh_hinweis = dt.datetime.now() - dt.timedelta(seconds=1)
    a.check()
    assert len(gezeigt) == 1
    a.jetzt = lambda: t0 + dt.timedelta(minutes=25)
    a.stehen_umschalten()                                       # „Ich setze mich wieder“
    assert a.stehen_seit is None and a.next["zyklus"] == t0 + dt.timedelta(minutes=25 + 45)
    a.stehen_umschalten()
    a.gang_umschalten()                                         # Platz verlassen beendet das Stehen
    assert a.stehen_seit is None and a.gang


def test_fenster_in_der_mitte():
    def lage(b, h):
        orte = []
        w = types.SimpleNamespace(update_idletasks=lambda: None, winfo_screenwidth=lambda: 1920, winfo_screenheight=lambda: 1080,
                                  winfo_reqwidth=lambda: b, winfo_reqheight=lambda: h, geometry=orte.append)
        fenster.mittig(w)
        return orte[0]
    assert lage(500, 590) == "+710+200"
    assert lage(3000, 2000) == "+0+0"  # größer als der Bildschirm: Titelleiste bleibt sichtbar


# ----- Arbeitsplatz einstellen und Selbstcheck -----
import arbeitsplatz as ap

AP = ap.inhalt()


def test_arbeitsplatz_daten_vollstaendig():
    ids = [q["id"] for g in AP["gruppen"] for q in g["fragen"]]
    assert len(ids) == len(set(ids)) == 33
    for g in AP["gruppen"]:
        for q in g["fragen"]:
            assert q["wenn_nein"] in ap.ART and q["text"] and q["tipp"] and q["asr"]
    for s in AP["schritte"]:
        plaetze = s.get("nur", list(konfig.ARBEITSPLATZ))
        assert not isinstance(s["text"], dict) or set(plaetze) <= set(s["text"])
        assert s["basis"] in ("sitzen", "stehen") and s["asr"]
        assert ap.figur_zu(s).size == (figur.W, figur.W)


def test_schritte_passen_zum_arbeitsplatz():
    sitz = ap.schritte(AP, "sitz")
    assert [s["id"] for s in sitz][-1] == "licht"                      # ohne Stehschritt
    assert "feste Höhe" in sitz[1]["text"]
    tisch = ap.schritte(AP, "tisch")
    assert tisch[-1]["id"] == "stehen" and "Fahr den Tisch hoch" in tisch[-1]["text"]


def test_selbstcheck_auswertung():
    a = {"A1": "Nein", "A2": "Weiß nicht", "C4": "Nein", "A3": "Ja", "A8": "Trifft nicht zu", "A5": "Nein"}
    erg = ap.auswertung(AP["gruppen"], a)
    assert [q["id"] for q, _ in erg["Bitte melden"]] == ["A1"]
    assert [q["id"] for q, _ in erg["Selbst beheben"]] == ["A2", "A5"]
    assert [q["id"] for q, _ in erg["Empfehlung"]] == ["C4"]


def test_selbstcheck_pdf(tmp_path):
    pfad = tmp_path / "check.pdf"
    a = {q["id"]: "Nein" for g in AP["gruppen"] for q in g["fragen"]}
    ap.pdf_schreiben(pfad, ap.pdf_bloecke(AP, a, "Jürgen Weiß", "Büro 2 (oben)", dt.date(2026, 12, 22)))
    roh = pfad.read_bytes()
    assert roh.startswith(b"%PDF-1.4") and roh.rstrip().endswith(b"%%EOF")
    xref = int(roh.rsplit(b"startxref", 1)[1].split()[0])
    assert roh[xref:xref + 4] == b"xref"
    pypdf = pytest.importorskip("pypdf")
    r = pypdf.PdfReader(pfad)
    text = " ".join(s.extract_text() for s in r.pages)
    assert len(r.pages) >= 2
    for teil in ("Jürgen Weiß", "Büro 2 (oben)", "22.12.2026", "Bitte melden (", "ersetzt sie nicht", "160 × 80 cm"):
        assert teil in text


def test_selbstcheck_erinnerung():
    cfg = {"selbstcheck_zuletzt": "", "selbstcheck_erinnert": ""}
    heute = dt.date(2027, 12, 22)
    assert not ap.faellig(cfg, heute)                                  # noch nie gemacht
    cfg["selbstcheck_zuletzt"] = "2027-01-10"
    assert not ap.faellig(cfg, heute)
    cfg["selbstcheck_zuletzt"] = "2026-12-21"
    assert ap.faellig(cfg, heute)
    cfg["selbstcheck_erinnert"] = "2027-12-01"
    assert not ap.faellig(cfg, heute)                                  # vor 21 Tagen abgelehnt
    cfg["selbstcheck_erinnert"] = "2027-11-01"
    assert ap.faellig(cfg, heute)


def test_selbstcheck_datum_wird_geprueft():
    schreib({"selbstcheck_zuletzt": "kaputt", "anleitung_gezeigt": "ja"})
    cfg = konfig.load_cfg(ALLE)
    assert cfg["selbstcheck_zuletzt"] == "" and cfg["anleitung_gezeigt"] is False
