"""Übungsgrafiken: zeichnet Strichfigur, Augen und Hände mit Pillow und interpoliert zwischen Phasen.

Winkel in Grad, absolut im Bild: 0 = nach unten, 90 = nach rechts, 180 = nach oben, -90 = nach links.
_l/_r: in der Vorderansicht links/rechts im Bild, in der Seitenansicht (Blick nach rechts) hinten/vorne.
"""
import math

from PIL import Image, ImageDraw

W = 240            # logische Bildgröße
BODEN = 218
SS = 3             # Überabtastung
UEBERGANG = 10     # Zwischenbilder je Phasenwechsel
MS = 70            # Millisekunden je Bild

HG = "#f4f8f5"
KOERPER = "#256d4b"
HINTEN = "#8fb9a3"
BETONT = "#e07b1f"
BETONT_HINTEN = "#f0bd8c"
ARM_VORN = "#174a33"   # hebt sich vom Rumpf ab
MOEBEL = "#b4bcc4"

L = {"rumpf": 60, "oa": 29, "ua": 27, "os": 39, "us": 39, "fuss": 15}

# Grundhaltungen; Phasen überschreiben nur, was abweicht
_KOMMON = {"rumpf": 0, "bauch": 0, "kopf": 0, "kopf_dx": 0, "kopf_drehung": 0, "drehung": 0, "schulter": 0,
           "schulter_dx": 0, "becken_dx": 0}
BASIS = {
    ("vorne", "stehen"): {**_KOMMON, "oa_l": -14, "ua_l": -6, "oa_r": 14, "ua_r": 6,
                          "os_l": -7, "us_l": -2, "os_r": 7, "us_r": 2, "fuss_l": -70, "fuss_r": 70, "os_f": 1},
    ("seite", "stehen"): {**_KOMMON, "oa_l": -6, "ua_l": 4, "oa_r": 4, "ua_r": 14,
                          "os_l": 0, "us_l": 0, "os_r": 0, "us_r": 0, "fuss_l": 90, "fuss_r": 90, "os_f": 1},
    ("vorne", "sitzen"): {**_KOMMON, "oa_l": -16, "ua_l": 8, "oa_r": 16, "ua_r": -8,
                          "os_l": -35, "us_l": -2, "os_r": 35, "us_r": 2, "fuss_l": -70, "fuss_r": 70, "os_f": .45},
    ("seite", "sitzen"): {**_KOMMON, "oa_l": 8, "ua_l": 50, "oa_r": 8, "ua_r": 55,
                          "os_l": 86, "us_l": 0, "os_r": 86, "us_r": 0, "fuss_l": 90, "fuss_r": 90, "os_f": 1},
    "augen": {"lid": 1, "x": 0, "y": 0, "fern": 0},
    "hand": {"spreiz": .4, "faust": 0, "dreh": 0},
    "handgelenk": {"unterarm": 90, "hand": 90, "helfer": 0},
}


def _ziel(p, grad, laenge):
    r = math.radians(grad)
    return (p[0] + math.sin(r) * laenge, p[1] + math.cos(r) * laenge)


class _Stift:
    def __init__(self, groesse):
        self.f = groesse * SS / W
        n = groesse * SS
        self.img = Image.new("RGB", (n, n), HG)
        self.d = ImageDraw.Draw(self.img)
        self.groesse = groesse

    def linie(self, punkte, farbe, breite):
        pts = [(x * self.f, y * self.f) for x, y in punkte]
        b = max(1, round(breite * self.f))
        self.d.line(pts, fill=farbe, width=b, joint="curve")
        for x, y in pts:
            self.d.ellipse((x - b / 2, y - b / 2, x + b / 2, y + b / 2), fill=farbe)

    def kreis(self, p, r, farbe, rand=None, breite=0):
        x, y, r = p[0] * self.f, p[1] * self.f, r * self.f
        self.d.ellipse((x - r, y - r, x + r, y + r), fill=farbe, outline=rand, width=round(breite * self.f))

    def ellipse(self, x0, y0, x1, y1, farbe):
        self.d.ellipse([v * self.f for v in (x0, y0, x1, y1)], fill=farbe)

    def rechteck(self, x0, y0, x1, y1, farbe, radius=4):
        self.d.rounded_rectangle([v * self.f for v in (x0, y0, x1, y1)], radius=radius * self.f, fill=farbe)

    def vieleck(self, punkte, farbe):
        self.d.polygon([(x * self.f, y * self.f) for x, y in punkte], fill=farbe)

    def fertig(self):
        return self.img.resize((self.groesse, self.groesse), Image.LANCZOS)


def _mix(a, b, t):
    a, b = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _mensch(u, p, groesse):
    s = _Stift(groesse)
    seite = u.get("ansicht", "vorne") == "seite"
    sitzt = u.get("basis", "stehen") == "sitzen"
    betont = set(u.get("betont", []))
    s.linie([(15, BODEN + 4), (W - 15, BODEN + 4)], MOEBEL, 2)

    # Vorwärtskinematik relativ zur Hüfte (0, 0)
    hb = 0 if seite else 9
    huefte = {"l": (-hb, 0), "r": (hb, 0)}
    bein = {}
    for k in "lr":
        knie = _ziel(huefte[k], p["os_" + k], L["os"] * p["os_f"])
        knoechel = _ziel(knie, p["us_" + k], L["us"])
        zehe = _ziel(knoechel, p["fuss_" + k], L["fuss"] if seite else 9)
        bein[k] = [huefte[k], knie, knoechel, zehe]
    x0 = W / 2 - (14 if seite and sitzt else 0) + p["becken_dx"] + u.get("versatz", 0)
    if sitzt:
        y0 = BODEN - L["us"] - (4 if seite else 14)
    else:
        y0 = BODEN - max(pt[1] for b in bein.values() for pt in b)

    rumpf = p["rumpf"]
    oben = _ziel((0, 0), 180 - rumpf, L["rumpf"])
    mitte = ((oben[0]) / 2 - p["bauch"], oben[1] / 2)
    hals = oben
    schulter_m = _ziel((0, 0), 180 - rumpf, L["rumpf"] - 6 + p["schulter"])
    schulter_m = (schulter_m[0] + p["schulter_dx"], schulter_m[1])
    sb = 0 if seite else 19 * math.cos(math.radians(p["drehung"]))
    quer = math.radians(rumpf)
    sch = {"l": (schulter_m[0] - sb * math.cos(quer), schulter_m[1] - sb * math.sin(quer)),
           "r": (schulter_m[0] + sb * math.cos(quer), schulter_m[1] + sb * math.sin(quer))}
    arm = {}
    for k in "lr":
        ell = _ziel(sch[k], p["oa_" + k], L["oa"])
        arm[k] = [sch[k], ell, _ziel(ell, p["ua_" + k], L["ua"])]
    kopf_m = _ziel((hals[0], hals[1]), 180 - rumpf - p["kopf"], 25)
    kopf_m = (kopf_m[0] + p["kopf_dx"], kopf_m[1])

    v = lambda pt: (pt[0] + x0, pt[1] + y0)
    farbe = lambda teil, hinten=False: (BETONT_HINTEN if hinten else BETONT) if teil in betont else (
        HINTEN if hinten else KOERPER)

    # Möbel
    if u.get("requisit") == "wand":
        s.rechteck(205, 20, 213, BODEN + 4, MOEBEL, 2)
    if u.get("requisit") == "schreibtisch" and seite:
        hx, hy = v(arm["r"][2])
        s.linie([(hx - 10, hy + 6), (W - 8, hy + 6)], MOEBEL, 6)          # Platte unter den Händen
        s.linie([(W - 16, hy + 6), (W - 16, BODEN + 2)], MOEBEL, 4)      # Tischbein
        s.linie([(W - 34, hy + 3), (W - 34, hy - 20)], MOEBEL, 4)        # Bildschirmfuß
        s.linie([(W - 40, hy - 18), (W - 31, hy - 64)], MOEBEL, 6)       # Bildschirm, leicht nach hinten geneigt
    if sitzt or u.get("requisit") == "stuhl":
        cx, cy = (x0, y0 + 7) if sitzt else (W / 2 + u.get("versatz", 0) - 42, BODEN - 38)
        if seite:
            s.linie([(cx - 20, cy), (cx + 20, cy)], MOEBEL, 6)
            s.linie([(cx - 20, cy), (cx - 24, cy - 52)], MOEBEL, 5)
            s.linie([(cx - 18, cy), (cx - 18, BODEN + 2)], MOEBEL, 4)
            s.linie([(cx + 18, cy), (cx + 18, BODEN + 2)], MOEBEL, 4)
        else:
            s.rechteck(cx - 26, cy - 58, cx + 26, cy - 14, MOEBEL, 8)
            s.linie([(cx - 28, cy), (cx + 28, cy)], MOEBEL, 7)
            s.linie([(cx - 25, cy), (cx - 25, BODEN + 2)], MOEBEL, 4)
            s.linie([(cx + 25, cy), (cx + 25, BODEN + 2)], MOEBEL, 4)

    def zeichne_bein(k):
        hinten = seite and k == "l"
        f = farbe("bein_" + k if "bein_" + k in betont else "beine", hinten)
        s.linie([v(x) for x in bein[k]], f, 9)

    def zeichne_arm(k):
        hinten = seite and k == "l"
        f = farbe("arm_" + k if "arm_" + k in betont else "arme", hinten)
        if f == KOERPER:
            f = ARM_VORN
        s.linie([v(x) for x in arm[k]], f, 7)
        s.kreis(v(arm[k][2]), 4.6, f)

    if seite:
        zeichne_arm("l")
        zeichne_bein("l")
    else:
        zeichne_bein("l")
    zeichne_bein("r")
    s.linie([v((0, 0)), v(mitte), v(hals)], farbe("rumpf"), 13 if seite else 15)
    s.linie([v(hals), v(kopf_m)], farbe("hals"), 7)
    if not seite:
        s.linie([v(sch["l"]), v(hals if not p["schulter"] else schulter_m), v(sch["r"])], farbe("schultern"), 9)
        s.linie([v(huefte["l"]), v(huefte["r"])], farbe("huefte"), 11)
    elif "schultern" in betont:
        s.kreis(v(schulter_m), 8, BETONT)
    if "huefte" in betont and seite:
        s.kreis(v((0, 0)), 8, BETONT)
    s.kreis(v(kopf_m), 15, farbe("kopf"))
    # Nase bzw. Blickrichtung
    nd = math.sin(math.radians(p["kopf_drehung"] + p["drehung"]))
    kx, ky = v(kopf_m)
    if seite:
        s.kreis((kx + 15, ky + 1), 3.2, farbe("kopf"))
    else:
        for dx in (-5, 5):
            ex = kx + dx * math.cos(math.radians(p["kopf_drehung"] + p["drehung"])) + nd * 9
            s.kreis((ex, ky - 2), 1.9, HG)
        s.linie([(kx - 5 + nd * 9, ky + 4), (kx + nd * 9, ky + 6.5), (kx + 5 + nd * 9, ky + 4)], HG, 1.6)
    if not seite:
        zeichne_arm("l")
    zeichne_arm("r")
    return s.fertig()


def _augen(u, p, groesse):
    s = _Stift(groesse)
    t = max(0, min(1, p["fern"]))
    # oben: Bildschirm (nah) blendet über zu Landschaft (fern)
    if u.get("szene", True):
        if t < 1:
            c = _mix(MOEBEL, HG, t)
            s.rechteck(75, 22, 165, 80, c, 6)
            s.linie([(120, 80), (120, 94)], c, 6)
            s.linie([(98, 95), (142, 95)], c, 5)
        if t > 0:
            s.vieleck([(62, 95), (102, 45), (134, 95)], _mix(HG, HINTEN, t))
            s.vieleck([(105, 95), (143, 30), (186, 95)], _mix(HG, KOERPER, t))
            s.kreis((75, 38), 10, _mix(HG, BETONT, t))
    for cx in (75, 165):
        cy = 155
        h = 25 * max(.06, p["lid"])
        s.ellipse(cx - 37, cy - h - 4, cx + 37, cy + h + 4, KOERPER)
        if p["lid"] > .15:
            s.ellipse(cx - 33, cy - h, cx + 33, cy + h, "#ffffff")
            r = min(14 - 3 * (1 - t), h)
            px, py = cx + p["x"] * 17, cy + p["y"] * 9
            s.kreis((px, py), r, BETONT)
            s.kreis((px, py), r * .5, "#2b2b2b")
    return s.fertig()


def _hand(u, p, groesse):
    s = _Stift(groesse)
    dr = p["dreh"]
    m = (120, 145)
    s.linie([(120 - dr * .3, 232), m], KOERPER, 34)
    s.kreis(m, 35, KOERPER)
    for i in range(4):
        g = 180 - (i - 1.5) * (7 + 13 * p["spreiz"]) - dr
        start = _ziel(m, 180 - (i - 1.5) * 26 - dr, 28)
        lang = (62 - abs(i - 1.4) * 7) * (1 - .78 * p["faust"])
        s.linie([start, _ziel(start, g, lang)], BETONT if p["faust"] < .5 else KOERPER, 14)
    d0 = _ziel(m, 108 - dr, 26)
    s.linie([d0, _ziel(d0, 128 + 30 * p["faust"] - 22 * p["spreiz"] - dr, 44 * (1 - .4 * p["faust"]))], KOERPER, 14)
    if p["faust"] > .5:
        s.linie([(98, 132), (142, 132)], HG, 2)
    return s.fertig()


def _handgelenk(u, p, groesse):
    s = _Stift(groesse)
    start = (25, 130)
    gelenk = _ziel(start, p["unterarm"], 105)
    s.linie([start, gelenk], KOERPER, 25)
    knoechel = _ziel(gelenk, p["hand"], 36)
    s.linie([gelenk, knoechel], BETONT, 20)
    finger = _ziel(knoechel, p["hand"] + (6 if p["hand"] > 90 else -6), 36)
    s.linie([knoechel, finger], BETONT, 13)
    if p["helfer"] > .05:
        c = _mix(HG, HINTEN, min(1, p["helfer"]))
        ansatz = _ziel(knoechel, p["hand"], 20)
        # Die helfende Hand greift von der Fingerseite und zieht zum Körper
        ri = 1 if p["hand"] < 90 else -1
        griff = _ziel(ansatz, p["hand"] + ri * 90, 13)
        s.linie([griff, (min(228, griff[0] + 35), max(14, min(226, griff[1] + ri * 34)))], c, 18)
        s.kreis(griff, 13, c)
    s.kreis(gelenk, 8, "#ffffff")
    return s.fertig()


_ZEICHNER = {"vorne": _mensch, "seite": _mensch, "augen": _augen, "hand": _hand, "handgelenk": _handgelenk}


def pose(u, phase):
    ansicht = u.get("ansicht", "vorne")
    if ansicht not in _ZEICHNER:
        raise ValueError(f"unbekannte Ansicht „{ansicht}“")
    schl = ansicht if ansicht in BASIS else (ansicht, u.get("basis", "stehen"))
    if schl not in BASIS:
        raise ValueError(f"unbekannte Grundhaltung „{u.get('basis')}“")
    grund = BASIS[schl]
    neu = phase.get("pose", {})
    fremd = set(neu) - set(grund)
    if fremd:
        raise ValueError(f"unbekannte Pose-Werte: {', '.join(sorted(fremd))}")
    return {**grund, **{k: float(x) for k, x in neu.items()}}


def bild(u, p, groesse=W):
    return _ZEICHNER[u.get("ansicht", "vorne")](u, p, groesse)


def ablauf(u):
    """Liste (Pose, Phasennummer, Dauer in ms) für eine Schleife."""
    phasen = u["phasen"]
    if not 2 <= len(phasen) <= 4:
        raise ValueError("2 bis 4 Phasen nötig")
    posen = [pose(u, ph) for ph in phasen]
    folge = []
    for i, ph in enumerate(phasen):
        folge.append((posen[i], i, max(MS, int(float(ph.get("halten", .7)) * 1000))))
        n = (i + 1) % len(phasen)
        for z in range(1, UEBERGANG):
            t = (1 - math.cos(math.pi * z / UEBERGANG)) / 2
            zw = {k: posen[i][k] + (posen[n][k] - posen[i][k]) * t for k in posen[i]}
            folge.append((zw, n, MS))
    return folge


def zeitplan(u):
    """Löst das Feld „ablauf“ in Schritte mit Start und Ende auf, dazu die Posen davor und danach.
    None, wenn die Übung keinen Zeitablauf hat."""
    if not u.get("ablauf"):
        return None
    phasen = u.get("phasen") or []
    if not isinstance(u["ablauf"], list) or not phasen:
        raise ValueError("„ablauf“ muss eine Liste sein und braucht „phasen“")
    plan, t, vorher = [], 0, pose(u, phasen[0])
    for block in u["ablauf"]:
        schritte, runden = block["schritte"], block.get("runden", 1)
        if isinstance(runden, bool) or not isinstance(runden, int) or not 1 <= runden <= 200:
            raise ValueError("„runden“ muss eine ganze Zahl von 1 bis 200 sein")
        zaehlen = block.get("zaehlen", [0])
        gesamt, zahl = runden * len(zaehlen), 0
        for runde in range(runden):
            for i, st in enumerate(schritte):
                if isinstance(st, list):
                    st = dict(zip(("phase", "weg", "halten"), st))
                weg, halten = float(st["weg"]), float(st["halten"])
                if weg < 0 or halten < 0 or weg + halten <= 0:
                    raise ValueError("Zeiten in „ablauf“ müssen größer als 0 sein")
                n = st.get("phase", 0)
                if n not in range(len(phasen)):
                    raise ValueError(f"„ablauf“ nennt die Phase {n}, vorhanden sind 0 bis {len(phasen) - 1}")
                nach = pose(u, st if "pose" in st else phasen[n])
                zahl += i in zaehlen
                plan.append({"ab": t, "weg": weg, "halten": halten, "bis": t + weg + halten, "von": vorher,
                             "nach": nach, "text": st.get("text", phasen[n].get("text", "")),
                             "zahl": zahl, "gesamt": gesamt, "start": runde == 0 and i == 0})
                t, vorher = t + weg + halten, nach
    if abs(t - u["dauer"]) > .01:
        raise ValueError(f"„ablauf“ dauert {t:g} s, „dauer“ ist aber {u['dauer']} s")
    return plan


def stand(plan, t):
    """Pose, Text und Schritt zum Zeitpunkt t (Sekunden seit Beginn)."""
    t = max(0, min(t, plan[-1]["bis"]))
    s = next((s for s in plan if t < s["bis"] - 1e-9), plan[-1])
    lauf = t - s["ab"]
    if lauf >= s["weg"]:
        p = s["nach"]
    else:
        # feste Zwischenstufen, damit sich die Bilder bei jeder Wiederholung wiederverwenden lassen
        stufen = max(3, min(20, round(s["weg"] * 1000 / MS)))
        z = int(lauf / s["weg"] * stufen) / stufen
        z = (1 - math.cos(math.pi * z)) / 2
        p = {k: round(a + (s["nach"][k] - a) * z, 3) for k, a in s["von"].items()}
    text = s["text"]
    if s["halten"] >= 3 and lauf >= s["weg"]:
        text += f" · noch {math.ceil(s['bis'] - t)} s"
    if s["gesamt"] > 1 and s["zahl"]:
        text += f" · {s['zahl']} von {s['gesamt']}"
    return p, text, s


def frames(u, groesse=W):
    """Liste (Bild, Phasennummer, Dauer in ms)."""
    return [(bild(u, p, groesse), n, ms) for p, n, ms in ablauf(u)]


def statisch(u, groesse=W):
    """Je Phase ein Bild, für Übersichten."""
    return [bild(u, pose(u, ph), groesse) for ph in u["phasen"]]
