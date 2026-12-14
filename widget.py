"""Tracker-Widget: kleines Fenster mit nächster Pause und Tagesfortschritt."""
import ctypes
import ctypes.wintypes
import math
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

import einstellungen
from konfig import IS_WIN

GRUND, TEXT, GRAU = "#ffffff", "#1f2933", "#5b6670"
NAMEN = {"stand": "Stehpause", "ex": "Übung"}


def zeilen(app, now):
    """(nächste Pause, Tagesziel, erledigte Pausen) als Text."""
    e = app.naechste_erinnerung()
    if app.gang:
        m = app.gang.minuten(now)
        oben = f"Unterwegs seit {m} min" if m else "Unterwegs"
    elif app.stehen_seit:
        oben = f"Im Stehen seit {int((now - app.stehen_seit).total_seconds() // 60)} min"
    elif app.is_paused():
        oben = f"Pausiert bis {app.paused_until:%H:%M}"
    elif not app.in_work_time():
        oben = "Außerhalb der Arbeitszeit"
    elif not e:
        oben = "Keine Pause geplant"
    else:
        rest = (e[1] - now).total_seconds()
        oben = f"{NAMEN[e[0]]} in {math.ceil(rest / 60)} min" if rest > 0 else f"{NAMEN[e[0]]} jetzt"
    tag = app.stat.tag()
    ist = int((tag["stehen"] + tag["bewegen"]) // 60)
    ziel = app.tagesziel()
    mitte = f"{ist} von {ziel} min Stehen/Bewegen" if ziel else f"{ist} min auf den Beinen"
    s, u = tag["stand"], tag["ex"]
    unten = f"{s} Stehpause{'' if s == 1 else 'n'} · {u} Übungspause{'' if u == 1 else 'n'}"
    return oben, mitte, unten


def anteile(tag, ziel):
    """Anteil von Stehen und Bewegen am Tagesziel, zusammen höchstens 1."""
    if not ziel:
        return 0, 0
    stehen = min(1, tag["stehen"] / 60 / ziel)
    return stehen, min(1 - stehen, tag["bewegen"] / 60 / ziel)


def ring(groesse, stehen, bewegen):
    n = groesse * 4
    img = Image.new("RGB", (n, n), GRUND)
    d = ImageDraw.Draw(img)
    rand, dicke = n // 24, n // 8
    box = (rand, rand, n - rand, n - rand)
    d.arc(box, 0, 360, fill="#e6e9ec", width=dicke)
    a = -90
    for teil, farbe in ((stehen, einstellungen.FARBEN["stehen"]), (bewegen, einstellungen.FARBEN["bewegen"])):
        if teil > 0:
            d.arc(box, a, a + teil * 360, fill=farbe, width=dicke)
            a += teil * 360
    return img.resize((groesse, groesse), Image.LANCZOS)


def sichtbar(x, y):
    """Liegt der Punkt auf einem angeschlossenen Bildschirm?"""
    if not IS_WIN:
        return True
    f = ctypes.windll.user32.MonitorFromPoint
    f.argtypes, f.restype = [ctypes.wintypes.POINT, ctypes.wintypes.DWORD], ctypes.c_void_p
    return bool(f(ctypes.wintypes.POINT(int(x), int(y)), 0))


class Widget:
    def __init__(self, app):
        self.app, self.alt, self.versteckt, self.zug = app, None, False, None
        w = self.w = tk.Toplevel(app.root)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.protocol("WM_DELETE_WINDOW", app.widget_umschalten)
        px = w.winfo_fpixels("1i") / 96
        self.groesse = int(58 * px)
        f = tk.Frame(w, bg=GRUND, padx=10, pady=8, highlightbackground="#c5ccd3", highlightthickness=1)
        f.pack()
        self.ring = tk.Label(f, bg=GRUND, fg=TEXT, compound="center", font=("Segoe UI", 10, "bold"))
        self.ring.grid(row=0, column=0, rowspan=4, padx=(0, 10))
        self.labels = []
        for i, (schrift, farbe) in enumerate(((("Segoe UI", 11, "bold"), TEXT), (("Segoe UI", 9), TEXT),
                                              (("Segoe UI", 9), GRAU))):
            # feste Breite, damit das Widget bei jeder Minute gleich groß bleibt
            x = tk.Label(f, bg=GRUND, fg=farbe, font=schrift, anchor="w", width=24 if i == 0 else 30)
            x.grid(row=i, column=1, sticky="w")
            self.labels.append(x)
        leiste = tk.Frame(f, bg=GRUND)
        leiste.grid(row=3, column=1, sticky="we", pady=(6, 0))
        leiste.columnconfigure(0, weight=1)

        def knopf(text, fn):
            return tk.Button(leiste, text=text, font=("Segoe UI", 9, "bold"), bg="#e8f3ec", fg="#1d5c3f",
                             activebackground="#d3e8db", relief="flat", bd=0, padx=4, pady=3, cursor="hand2", command=fn)

        self.uebung = knopf("Übung machen", lambda: app.show("ex"))
        self.knopf = knopf("", app.gang_umschalten)
        self.stehen = knopf("", app.stehen_umschalten)
        for i, k in enumerate((self.uebung, self.knopf, self.stehen)):
            k.grid(row=i, column=0, sticky="we", pady=(0 if i == 0 else 4, 0))
        for x in (f, self.ring, *self.labels):
            x.bind("<Button-1>", self.greifen)
            x.bind("<B1-Motion>", self.ziehen)
            x.bind("<ButtonRelease-1>", self.loslassen)
            x.bind("<Double-Button-1>", lambda e: einstellungen.oeffnen(app, "statistik"))
            x.bind("<Button-3>", self.menue)
        zu = tk.Label(f, text="×", bg=GRUND, fg=GRAU, font=("Segoe UI", 11), cursor="hand2")
        zu.place(relx=1, rely=0, x=4, y=-6, anchor="ne")
        zu.bind("<Button-1>", lambda e: app.widget_umschalten())
        self.aktualisieren()
        self.platzieren()
        w.deiconify()

    def platzieren(self):
        w = self.w
        w.update_idletasks()
        b, h = w.winfo_reqwidth(), w.winfo_reqheight()
        pos = self.app.cfg["widget_pos"]
        if not pos or not sichtbar(pos[0] + b / 2, pos[1] + h / 2):
            pos = [w.winfo_screenwidth() - b - 30, w.winfo_screenheight() - h - 90]
        w.geometry(f"+{pos[0]}+{pos[1]}")

    def aktualisieren(self):
        """Wird jede Sekunde aufgerufen, zeichnet nur bei Änderungen neu."""
        app = self.app
        # Das Hinweisfenster zeigt selbst Uhr und Knöpfe
        offen = bool(app.popup or (app.gang and app.gang.w))
        if self.versteckt != offen:
            self.versteckt = offen
            self.w.withdraw() if self.versteckt else self.w.deiconify()
        tag, ziel = app.stat.tag(), app.tagesziel()
        st, be = anteile(tag, ziel)
        mitte = f"{int((st + be) * 100)} %" if ziel else str(tag["stand"] + tag["ex"])
        for k, an, text in ((self.knopf, app.gang, "✓ Bin wieder da" if app.gang else "→ Ich verlasse den Arbeitsplatz"),
                            (self.stehen, app.stehen_seit,
                             "↓ Ich setze mich wieder" if app.stehen_seit else "↑ Ich arbeite im Stehen")):
            k.config(text=text, bg="#e07b1f" if an else "#e8f3ec", fg="#1f2933" if an else "#1d5c3f")
        for k in (self.uebung, self.stehen):  # unterwegs gibt es nur die Rückkehr
            if app.gang and k.winfo_manager():
                k.grid_remove()
            elif not app.gang and not k.winfo_manager():
                k.grid()
        neu = (*zeilen(app, app.jetzt()), mitte, round(st, 2), round(be, 2))
        if neu == self.alt:
            return
        self.alt = neu
        for x, text in zip(self.labels, neu):
            x.config(text=text)
        self.bild = ImageTk.PhotoImage(ring(self.groesse, st, be), master=self.w)
        self.ring.config(image=self.bild, text=mitte)

    # ----- Bedienung -----
    def greifen(self, e):
        self.zug = (e.x_root - self.w.winfo_x(), e.y_root - self.w.winfo_y())
        self.start = (self.w.winfo_x(), self.w.winfo_y())

    def ziehen(self, e):
        if self.zug:
            self.w.geometry(f"+{e.x_root - self.zug[0]}+{e.y_root - self.zug[1]}")

    def loslassen(self, e):
        pos = (self.w.winfo_x(), self.w.winfo_y())
        if self.zug and pos != self.start:
            self.app.cfg["widget_pos"] = list(pos)
            self.app.sichere_cfg()
        self.zug = None

    def menue(self, e):
        app = self.app
        m = tk.Menu(self.w, tearoff=False)
        for eintrag in (("Bin wieder da" if app.gang else "Ich verlasse den Arbeitsplatz", app.gang_umschalten),
                        False if app.gang else ("Ich setze mich wieder" if app.stehen_seit else "Ich arbeite im Stehen",
                                               app.stehen_umschalten),
                        ("Stehpause jetzt", lambda: app.show("stand")), ("Übung jetzt", lambda: app.show("ex")),
                        ("Fortsetzen" if app.is_paused() else "1 Stunde pausieren", app.toggle_pause), None,
                        ("Tagesstatistik", lambda: einstellungen.oeffnen(app, "statistik")),
                        ("Einstellungen", lambda: einstellungen.oeffnen(app)), None,
                        ("Widget ausblenden", app.widget_umschalten)):
            if eintrag:
                m.add_command(label=eintrag[0], command=eintrag[1])
            elif eintrag is None:
                m.add_separator()
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()
