"""Hinweisfenster für Stehpause und Übung, mit Animation und Countdown."""
import io
import math
import os
import random
import time
import tkinter as tk
import wave
from tkinter import ttk

from PIL import ImageTk

import figur
from sprache import FERTIG, LANG, NOCH, RESTZEIT, ansage, sprechtext, stimme
from konfig import APP, lies_json, ressource
from uebungen import HALTUNG

BREITE = 400
VORLAUF = 3         # Sekunden zwischen „Starten“ und Übungsbeginn
TON_AB = 5          # Ton nach Haltezeiten ab dieser Länge in Sekunden
TAKT = 70           # Millisekunden zwischen zwei Bildern

STEHTEXT = {
    "tisch": ("Zeit für eine Stehpause", "Fahr den Tisch hoch und arbeite {d} Minuten im Stehen weiter.",
              "Fahr den Tisch wieder herunter und setz dich."),
    "pult": ("Zeit für eine Stehpause", "Wechsle für {d} Minuten an deinen Stehplatz, zum Beispiel zum Lesen, "
                                        "Telefonieren oder Besprechen.", "Du kannst dich wieder setzen."),
    "sitz": ("Zeit aufzustehen", "Steh für {d} Minuten auf: telefoniere, hol dir etwas oder geh ein paar Schritte.",
             "Du kannst dich wieder setzen."),
}


def mittig(w):
    """Fenster in die Bildschirmmitte setzen, 90 Pixel bleiben für Titel- und Taskleiste."""
    w.update_idletasks()
    x = max(0, (w.winfo_screenwidth() - w.winfo_reqwidth()) // 2)
    y = max(0, (w.winfo_screenheight() - w.winfo_reqheight() - 90) // 2)
    w.geometry(f"+{x}+{y}")


def beep():
    if os.name == "nt":
        import winsound
        winsound.MessageBeep(winsound.MB_ICONASTERISK)


def leiser_ton():
    """Kurzer leiser Ton zum Wechseln. Dauert 0,12 s; die Uhr rechnet mit echter Zeit und verliert nichts."""
    if os.name != "nt":
        return
    import winsound
    n, rate = 1920, 16000
    daten = b"".join(int(3500 * math.sin(math.pi * i / n) * math.sin(2 * math.pi * 620 * i / rate)).to_bytes(
        2, "little", signed=True) for i in range(n))
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(daten)
    try:
        winsound.PlaySound(puffer.getvalue(), winsound.SND_MEMORY)
    except RuntimeError:
        pass  # kein Tongerät


class Animation(ttk.Frame):
    """Spielt die Phasen einer Übung in einer Schleife ab."""

    def __init__(self, parent, groesse):
        super().__init__(parent)
        self.groesse = groesse
        self.bild = ttk.Label(self)
        self.bild.pack()
        self.text = ttk.Label(self, font=("Segoe UI", 10, "bold"), anchor="center")
        self.text.pack(fill="x", pady=(4, 0))
        self.job = None
        self.cache = {}
        self.gefuehrt, self.gezeigt = {}, None
        self.bind("<Destroy>", lambda e: e.widget is self and self.stopp())

    def zeige(self, u):
        self.stopp()
        if not u.get("phasen"):
            self.bild.config(image="")
            self.text.config(text="")
            return
        if u["id"] not in self.cache:
            self.cache[u["id"]] = [(ImageTk.PhotoImage(b, master=self), n, ms)
                                   for b, n, ms in figur.frames(u, self.groesse)]
        self.folge, self.u, self.i = self.cache[u["id"]], u, 0
        self.naechstes()

    def naechstes(self):
        img, n, ms = self.folge[self.i]
        self.bild.config(image=img)
        self.text.config(text=f"{n + 1}/{len(self.u['phasen'])}  {self.u['phasen'][n].get('text', '')}")
        self.i = (self.i + 1) % len(self.folge)
        self.job = self.after(ms, self.naechstes)

    def stelle(self, u, plan, t):
        """Zeigt die Übung zum Zeitpunkt t ihres Zeitplans; vor Beginn (t < 0) den Vorlauf. Liefert den Schritt."""
        self.stopp()
        p, text, schritt = figur.stand(plan, t)
        if t < 0:
            text = f"Gleich geht's los: {math.ceil(-t)}"
        elif t >= plan[-1]["bis"]:
            text = "Übung fertig"
        schl = (u["id"], *p.values())
        if schl not in self.gefuehrt:
            self.gefuehrt[schl] = ImageTk.PhotoImage(figur.bild(u, p, self.groesse), master=self)
        if schl != self.gezeigt:
            self.bild.config(image=self.gefuehrt[schl])
            self.gezeigt = schl
        if self.text.cget("text") != text:
            self.text.config(text=text)
        return schritt

    def stopp(self):
        self.gezeigt = None if self.job else self.gezeigt
        if self.job:
            self.after_cancel(self.job)
            self.job = None


class Hinweis:
    """kette: Sekunden, über die Übungen aneinandergereiht werden (0 = eine einzelne Übung)."""

    def __init__(self, app, kind, kette=0):
        self.app, self.kind, self.kette = app, kind, kette
        self.laeuft = self.fertig = False
        self.secs, self.job, self.u = 0, None, None
        self.plan = self.beginn = self.letzter = self.schritt = None
        self.gesagt, self.noch = set(), None
        self.ist_klein = False
        w = self.w = tk.Toplevel(app.root)
        w.title(APP)
        w.attributes("-topmost", True)
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.schliessen)
        px = w.winfo_fpixels("1i") / 96
        umbruch = int(BREITE * px)
        rahmen = ttk.Frame(w, padding=18)
        rahmen.pack(fill="both", expand=True)
        self.breite = ttk.Frame(rahmen, width=umbruch)  # hält die Breite, wenn sich der Text unter dem Bild ändert
        self.titel = ttk.Label(rahmen, font=("Segoe UI", 16, "bold"), wraplength=umbruch)
        self.text = ttk.Label(rahmen, wraplength=umbruch, justify="left", font=("Segoe UI", 11))
        self.anim = Animation(rahmen, int(min((240 if kind == "ex" else 170) * px, w.winfo_screenheight() * .26)))
        self.details = ttk.Label(rahmen, wraplength=umbruch, justify="left", font=("Segoe UI", 10))
        self.uhr = ttk.Label(rahmen, font=("Segoe UI", 28, "bold"))
        self.knoepfe = ttk.Frame(rahmen)
        self.inhalt()
        self.gross()
        self.platzieren()
        beep()

    # ----- Aufbau -----
    def gross(self):
        self.ist_klein = False
        for x in (self.breite, self.titel, self.text, self.anim, self.details, self.uhr, self.knoepfe):
            x.pack_forget()
        self.breite.pack()
        self.titel.pack(anchor="w")
        if self.kind == "stand":
            self.text.pack(anchor="w", pady=(6, 8))
        if self.u and not self.fertig:
            if self.u.get("phasen"):
                self.anim.pack(pady=4)
            self.details.pack(anchor="w", pady=(4, 0))
        self.uhr.pack(pady=(6, 0))
        self.knoepfe.pack(fill="x", pady=(10, 0))

    def klein(self):
        """Während des Stehens nur Uhr und Knöpfe zeigen."""
        self.ist_klein = True
        for x in (self.breite, self.titel, self.text, self.anim, self.details):
            x.pack_forget()
        self.anim.stopp()
        self.knopf_lauf(klein=True)
        self.platzieren()

    def wieder_gross(self):
        self.gross()
        if self.u and not self.plan:  # mit Zeitplan setzt der nächste Takt an der richtigen Stelle fort
            self.anim.zeige(self.u)
        self.knopf_lauf()
        self.platzieren()

    def platzieren(self):
        w = self.w
        w.geometry("")
        if not self.ist_klein:
            mittig(w)
            return
        w.update_idletasks()  # die kleine Uhr läuft neben der Arbeit, deshalb in der Ecke
        x = max(0, w.winfo_screenwidth() - w.winfo_reqwidth() - 30)
        y = max(0, w.winfo_screenheight() - w.winfo_reqheight() - 90)
        w.geometry(f"+{x}+{y}")

    def set_knoepfe(self, spec):
        for c in self.knoepfe.winfo_children():
            c.destroy()
        for label, cmd in spec:
            ttk.Button(self.knoepfe, text=label, command=cmd).pack(side="left", padx=(0, 6))

    def zeige_uhr(self):
        self.uhr.config(text=f"{self.secs // 60:02d}:{self.secs % 60:02d}")

    # ----- Inhalt -----
    def waehle(self):
        pool = self.app.uebungs_pool()
        rest = [k for k in pool if k != self.app.last_ex] or pool
        if not rest:
            return None
        self.app.last_ex = random.choice(rest)
        return self.app.uebungen[self.app.last_ex]

    def inhalt(self):
        app = self.app
        spaeter = (f"Später ({app.cfg['snooze']} min)", lambda: app.finish(self.kind, "snooze"))
        weg = ("Überspringen", lambda: app.finish(self.kind, "skip"))
        if self.kind == "stand":
            d = app.stehdauer()
            platz = app.arbeitsplatz()
            titel, text, _ = STEHTEXT[platz]
            self.titel.config(text=titel)
            tipps = [t for t in lies_json(ressource("daten", "tipps.json"), []) if platz in t.get("platz", STEHTEXT)]
            t = random.choice(tipps) if tipps else None
            tipp = f"\n\nTipp: {t['text']}\n(Quelle: {t['quelle']})" if t else ""
            self.text.config(text=text.format(d=d) + tipp)
            self.secs = d * 60
            self.set_knoepfe([("Starten", self.start), spaeter, weg])
        else:
            self.lade_uebung()
            spec = [("Starten", self.start)]
            if len(app.uebungs_pool()) > 1:
                spec.append(("Andere Übung", self.andere))
            self.set_knoepfe(spec + [spaeter, weg])
        self.zeige_uhr()

    def lade_uebung(self):
        u = self.u = self.waehle()
        self.titel.config(text=u["name"])
        self.secs = u["dauer"]
        self.plan = None
        self.anim.zeige(u)
        z = [f"{u['region']} · {HALTUNG[u['haltung']]}" if u.get("region") else HALTUNG[u["haltung"]]]
        if u.get("ziel"):
            z.append(f"Ziel: {u['ziel']}")
        z += [f"{n}. {s}" for n, s in enumerate(u["schritte"], 1)]
        if u.get("atmung"):
            z.append(f"Atmung: {u['atmung']}")
        if u.get("vorsicht"):
            z.append(f"Vorsicht: {u['vorsicht']}")
        if self.kette and self.app.cfg["stand_on"] and self.app.arbeitsplatz() == "tisch":
            z.append("\nDanach: Tisch wieder herunterfahren.")
        self.details.config(text="\n".join(z))
        self.zeige_uhr()

    def andere(self):
        self.lade_uebung()
        self.gross()
        self.platzieren()

    # ----- Ablauf -----
    def start(self):
        self.laeuft = True
        self.knopf_lauf()
        self.beginne()

    def beginne(self):
        """Startet Uhr und Figur auf gemeinsamer Zeitbasis."""
        self.plan = figur.zeitplan(self.u) if self.u else None
        self.schritt, self.letzter = None, time.monotonic()
        self.dauer = self.secs
        # Die Übung beginnt nach dem Vorlauf; in der Stehpause läuft die Uhr sofort
        vorlauf = VORLAUF if self.plan else 0
        self.beginn = self.letzter + (vorlauf if self.kind == "ex" else 0)
        self.uebung_ab = self.letzter + vorlauf
        self.gesagt, self.noch = set(), None
        if self.plan:
            self.sage(sprechtext(self.u["name"]))
        self.countdown()

    def sage(self, text):
        """Spricht, wenn eingeschaltet. True, wenn etwas zu hören ist."""
        return bool(text) and self.app.cfg["sprechen"] and stimme.sprich(text)

    def knopf_lauf(self, klein=False):
        spec = [("Fertig", lambda: self.app.finish(self.kind, "done"))]
        if self.kind == "stand":
            spec.append(("Vergrößern", self.wieder_gross) if klein else ("Verkleinern", self.klein))
        elif self.kette:
            spec.append(("Nächste Übung", self.naechste))
        spec.append(("Abbrechen", lambda: self.app.finish(self.kind, "skip")))
        self.set_knoepfe(spec)

    def countdown(self):
        jetzt = time.monotonic()
        luecke = jetzt - self.letzter
        if luecke > 5:  # Ruhezustand nicht mitzählen
            self.beginn += luecke
            self.uebung_ab += luecke
        self.letzter = jetzt
        secs = max(0, min(self.dauer, math.ceil(self.dauer - (jetzt - self.beginn))))
        if secs != self.secs:
            self.secs = secs
            self.zeige_uhr()
        if self.plan and not self.ist_klein:
            t = jetzt - self.uebung_ab
            neu = self.anim.stelle(self.u, self.plan, t)
            alt, self.schritt = self.schritt, neu if t >= 0 else None
            gesprochen = False
            if self.schritt and neu is not alt:
                gesprochen = self.sage(ansage(alt, neu, self.gesagt))
            elif self.schritt and neu["halten"] >= LANG and neu["bis"] - t <= RESTZEIT and self.noch is not neu:
                self.noch = neu
                self.sage(NOCH)
            if alt and neu is not alt and alt["halten"] >= TON_AB and not gesprochen:
                leiser_ton()
        if self.secs <= 0:
            self.job = None
            self.naechste() if self.kind == "ex" else self.ende()
            return
        self.job = self.w.after(TAKT, self.countdown)

    def naechste(self):
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None
        self.kette = max(0, self.kette - (self.dauer - self.secs))
        if self.kette <= 0:
            self.ende()
            return
        if not self.app.cfg["sprechen"]:
            beep()
        self.andere()
        self.beginne()

    def ende(self):
        self.laeuft, self.fertig, self.kette = False, True, 0
        if not (self.plan and self.sage(FERTIG)):
            beep()
        if self.kind == "stand" and self.app.folgt_bewegung():
            self.app.finish("stand", "done")
            return
        self.anim.stopp()
        self.titel.config(text="Geschafft!")
        self.text.config(text=STEHTEXT[self.app.arbeitsplatz()][2])
        self.secs = 0
        self.zeige_uhr()
        self.gross()
        self.set_knoepfe([("Schließen", lambda: self.app.finish(self.kind, "done"))])
        self.platzieren()
        self.w.lift()
        self.job = self.w.after(60_000, lambda: self.app.finish(self.kind, "done"))

    def schliessen(self):
        """Das X: nach dem Countdown erledigt, vorher verschoben."""
        self.app.finish(self.kind, "done" if self.fertig else "snooze")

    def zerstoeren(self):
        stimme.stopp()
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None
        self.w.destroy()
