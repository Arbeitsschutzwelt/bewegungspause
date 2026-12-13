"""Einstellungsfenster mit Statistik und Info."""
import datetime as dt
import os
import shutil
import sys
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

import sprache

from konfig import (APP, ARBEITSPLATZ, DATEN_DIR, EINSTEIGER, GESUNDHEIT, GRENZEN, IMPRESSUM, IS_WIN, PROFILE, QUELLEN,
                    TATEN, VERSION, hinweise, parse_hm, ressource, rhythmus, save_cfg)
from statistik import Statistik

DAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
FARBEN = {"sitzen": "#8a94a0", "stehen": "#2f6fb3", "bewegen": "#e07b1f"}
ZAHLEN = {"stand_interval": "Stehpause alle", "stand_duration": "Dauer im Stehen", "stand_max": "Max. Stehpausen",
          "ex_interval": "Übung alle", "ex_max": "Max. Übungen", "idle_reset": "Abwesend", "snooze": "Später", "tagesziel": "Tagesziel"}


def launch_cmd():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    return f'"{exe}" "{ressource("bewegungspause.py")}"'


def set_autostart(on):
    if not IS_WIN:
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run",
                        0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, APP, 0, winreg.REG_SZ, launch_cmd())
        else:
            try:
                winreg.DeleteValue(key, APP)
            except FileNotFoundError:
                pass


def oeffnen(app, tab=None):
    if app.settings_win:
        app.settings_win.fenster.lift()
        if tab:
            app.settings_win.zeige_tab(tab)
        return
    app.settings_win = Einstellungen(app, tab)


def logo(fenster, breite):
    """NAS-Logo als Tk-Bild. Das Fenster hält die Referenz, sonst verschwindet das Bild."""
    img = Image.open(ressource("daten", "nas-logo.png"))
    b = int(breite * fenster.winfo_fpixels("1i") / 96)
    bild = ImageTk.PhotoImage(img.resize((b, b * img.height // img.width), Image.LANCZOS), master=fenster)
    fenster.bilder = [*getattr(fenster, "bilder", []), bild]
    return bild


def anleitung():
    """Öffnet die Anleitung im Browser. Kopie, weil die .exe ihre Dateien beim Beenden wieder löscht."""
    ziel = os.path.join(DATEN_DIR, "anleitung")
    try:
        shutil.copytree(ressource("anleitung"), ziel, dirs_exist_ok=True)
        os.startfile(os.path.join(ziel, "anleitung.html"))
    except OSError as err:
        messagebox.showerror(APP, f"Die Anleitung lässt sich nicht öffnen:\n{err}")


def frage_arbeitsplatz(app, erststart=False):
    """Fragt einmalig nach dem Arbeitsplatz. Wird das Fenster nur geschlossen, kommt die Frage beim nächsten Start.
    Beim ersten Start mit Begrüßung; danach öffnen sich die Einstellungen."""
    w = tk.Toplevel(app.root)
    w.title(APP)
    w.resizable(False, False)
    w.attributes("-topmost", True)
    f = ttk.Frame(w, padding=20)
    f.pack()
    if erststart:
        ttk.Label(f, image=logo(w, 190)).pack(anchor="w", pady=(0, 12))
        ttk.Label(f, text=f"Willkommen bei {APP}", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(f, text="Die App erinnert dich im Hintergrund an Stehpausen und kurze Übungen. Du findest sie als "
                          "grünes Symbol unten rechts neben der Uhr.\n\n" + GESUNDHEIT, justify="left",
                  wraplength=int(440 * w.winfo_fpixels("1i") / 96)).pack(anchor="w", pady=(6, 16))
    frage = not app.cfg["updates"]
    suchen = tk.BooleanVar(w, value=False)
    if frage:
        ttk.Checkbutton(f, variable=suchen, text="Einmal täglich bei GitHub nach einer neuen Version suchen\n"
                        "(dabei wird deine IP-Adresse an GitHub übertragen)").pack(anchor="w", pady=(0, 16))
    ttk.Label(f, text="Wie ist dein Arbeitsplatz ausgestattet?", font=("Segoe UI", 13, "bold")).pack(anchor="w")
    ttk.Label(f, text="Danach richtet sich, was die App in Stehpausen vorschlägt.\n"
                      "Du kannst es später in den Einstellungen ändern.").pack(anchor="w", pady=(6, 12))

    def zu():
        w.destroy()
        if erststart:
            oeffnen(app)

    def waehle(k):
        if app.settings_win:
            app.settings_win.platz.set(ARBEITSPLATZ[k])
        app.cfg["arbeitsplatz"] = k
        if frage:
            app.cfg["updates"] = "ja" if suchen.get() else "nein"
        try:
            save_cfg(app.cfg)
        except OSError as err:
            messagebox.showerror(APP, f"Speichern fehlgeschlagen:\n{err}")
        app.reset_timers(dt.datetime.now())
        app.icon.update_menu()
        zu()

    w.protocol("WM_DELETE_WINDOW", zu)
    for k, name in ARBEITSPLATZ.items():
        ttk.Button(f, text=name, command=lambda k=k: waehle(k)).pack(fill="x", pady=3)
    w.update_idletasks()
    w.geometry(f"+{(w.winfo_screenwidth() - w.winfo_reqwidth()) // 2}+{(w.winfo_screenheight() - w.winfo_reqheight()) // 3}")
    w.lift()
    w.focus_force()
    return w


class Rollbereich(ttk.Frame):
    """Rahmen, der einen Rollbalken bekommt, wenn der Inhalt (innen) nicht hineinpasst."""

    def __init__(self, parent):
        super().__init__(parent)
        farbe = ttk.Style(self).lookup("TFrame", "background") or "SystemButtonFace"
        self.cv = tk.Canvas(self, highlightthickness=0, bg=farbe)
        self.balken = ttk.Scrollbar(self, command=self.cv.yview)
        self.cv.config(yscrollcommand=self.balken.set)
        self.innen = ttk.Frame(self.cv, padding=14)
        self.cv.create_window(0, 0, window=self.innen, anchor="nw")
        self.cv.pack(side="left", fill="both", expand=True)
        for x in (self.cv, self.innen):
            x.bind("<Configure>", self.pruefe)

    def zu_hoch(self):
        return self.innen.winfo_reqheight() > self.cv.winfo_height() > 1

    def pruefe(self, _=None):
        self.cv.config(scrollregion=(0, 0, self.innen.winfo_reqwidth(), self.innen.winfo_reqheight()))
        if self.zu_hoch():
            self.balken.pack(side="right", fill="y", before=self.cv)
        else:
            self.cv.yview_moveto(0)
            self.balken.pack_forget()

    def rolle(self, delta):
        if self.zu_hoch():
            self.cv.yview_scroll(-1 if delta > 0 else 1, "units")


class Einstellungen:
    def __init__(self, app, tab=None):
        self.app, self.c, self.v = app, app.cfg, {}
        w = self.fenster = tk.Toplevel(app.root)
        w.title(f"{APP} – Einstellungen")
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.schliessen)
        self.px = w.winfo_fpixels("1i") / 96
        self.nb = ttk.Notebook(w)
        self.nb.pack(fill="both", expand=True, padx=10, pady=10)
        self.tabs = {}
        for name, titel, bau in (("rhythmus", "Rhythmus", self.tab_rhythmus), ("uebungen", "Übungen", self.tab_uebungen),
                                 ("allgemein", "Allgemein", self.tab_allgemein),
                                 ("statistik", "Statistik", self.tab_statistik), ("info", "Info", self.tab_info),
                                 ("impressum", "Impressum", self.tab_impressum)):
            f = self.tabs[name] = Rollbereich(self.nb)
            self.nb.add(f, text=titel)
            bau(f.innen)
        bf = ttk.Frame(w)
        bf.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Label(bf, image=logo(w, 84)).pack(side="left")
        ttk.Button(bf, text="Bedienungsanleitung", command=anleitung).pack(side="left", padx=10)
        ttk.Button(bf, text="Speichern", command=self.speichern).pack(side="right")
        ttk.Button(bf, text="Abbrechen", command=self.schliessen).pack(side="right", padx=6)
        for x in (*(self.v[k] for k in ("stand_on", "ex_on", "stand_interval", "stand_duration", "ex_interval")),
                  *self.exv.values()):
            x.trace_add("write", lambda *a: self.zeige_hinweise())
        self.profil_gewaehlt()
        if tab:
            self.zeige_tab(tab)
        self.anpassen()
        w.bind("<MouseWheel>", self.rad)
        w.lift()
        w.focus_force()

    def zeige_tab(self, name):
        self.zeichne_statistik()
        self.nb.select(self.tabs[name])

    def anpassen(self):
        """Alle Reiter gleich groß, aber nie höher als der Bildschirm."""
        w = self.fenster
        w.update_idletasks()
        frei = w.winfo_screenheight() - int(225 * self.px)  # Titel, Reiter, Knopfleiste, Taskleiste
        breite = max(f.innen.winfo_reqwidth() for f in self.tabs.values())
        hoehe = max(f.innen.winfo_reqheight() for f in self.tabs.values())
        for f in self.tabs.values():
            f.cv.config(width=breite, height=min(hoehe, frei))
        w.update_idletasks()
        x = (w.winfo_screenwidth() - w.winfo_reqwidth()) // 2
        y = (w.winfo_screenheight() - int(80 * self.px) - w.winfo_reqheight()) // 2
        w.geometry(f"+{max(0, x)}+{max(0, y)}")

    def rad(self, e):
        if e.widget.winfo_class() in ("TCombobox", "TSpinbox", "Treeview", "Text"):
            return
        for f in self.tabs.values():
            if f.winfo_ismapped():
                f.rolle(e.delta)

    def schliessen(self):
        self.fenster.destroy()
        self.app.settings_win = None

    # ----- Bausteine -----
    def spin(self, parent, row, label, key, unit):
        lo, hi = GRENZEN[key]
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4)
        self.v[key] = tk.StringVar(value=str(self.c[key]))
        s = ttk.Spinbox(parent, from_=lo, to=hi, textvariable=self.v[key], width=6)
        s.grid(row=row, column=1, sticky="w", padx=6)
        ttk.Label(parent, text=unit).grid(row=row, column=2, sticky="w")
        return s

    def check(self, parent, row, label, key):
        self.v[key] = tk.BooleanVar(value=self.c[key])
        ttk.Checkbutton(parent, text=label, variable=self.v[key]).grid(row=row, column=0, columnspan=3, sticky="w", pady=3)

    def absatz(self, parent, **kw):
        return ttk.Label(parent, wraplength=int(440 * self.px), justify="left", **kw)

    # ----- Reiter -----
    def tab_rhythmus(self, t):
        ttk.Label(t, text="Arbeitsplatz").grid(row=0, column=0, sticky="w", pady=4)
        self.platz = ttk.Combobox(t, state="readonly", width=32, values=list(ARBEITSPLATZ.values()))
        self.platz.set(ARBEITSPLATZ[self.app.arbeitsplatz()])
        self.platz.grid(row=0, column=1, columnspan=2, sticky="w", padx=6)
        self.platz.bind("<<ComboboxSelected>>", lambda e: self.profil_gewaehlt())
        ttk.Label(t, text="Voreinstellung").grid(row=1, column=0, sticky="w", pady=4)
        self.profil = ttk.Combobox(t, state="readonly", width=32, values=[p["name"] for p in PROFILE.values()])
        self.profil.set(PROFILE[self.c["profil"]]["name"])
        self.profil.grid(row=1, column=1, columnspan=2, sticky="w", padx=6)
        self.profil.bind("<<ComboboxSelected>>", lambda e: self.profil_gewaehlt())
        self.profil_text = self.absatz(t)
        self.profil_text.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 8))
        self.check(t, 3, "Stehpausen aktiv", "stand_on")
        self.check(t, 4, "Bewegungsübungen aktiv", "ex_on")
        self.check(t, 5, "Zur Stehpause eine Steh-Übung vorschlagen", "stand_exercise")
        self.spin(t, 6, "Tagesziel Stehen + Bewegen", "tagesziel", "Minuten (0 = aus)")
        self.check(t, 7, "Bei Rückstand zusätzliche Stehphasen (nur Empfohlen)", "nachholen")
        eigen = ttk.LabelFrame(t, text="Eigene Zeiten (nur bei „Benutzerdefiniert“)", padding=8)
        eigen.grid(row=8, column=0, columnspan=3, sticky="we", pady=8)
        self.eigene_felder = [
            self.spin(eigen, 0, "Stehpause alle", "stand_interval", "Minuten"),
            self.spin(eigen, 1, "Dauer im Stehen", "stand_duration", "Minuten"),
            self.spin(eigen, 2, "Übung alle", "ex_interval", "Minuten"),
            self.spin(eigen, 3, "Max. Stehpausen pro Tag", "stand_max", "(0 = unbegrenzt)"),
            self.spin(eigen, 4, "Max. Übungen pro Tag", "ex_max", "(0 = unbegrenzt)"),
        ]
        self.hinweis = self.absatz(t, foreground="#8a4b00")
        self.hinweis.grid(row=9, column=0, columnspan=3, sticky="w")

    def platz_id(self):
        return list(ARBEITSPLATZ)[self.platz.current()]

    def profil_id(self):
        return list(PROFILE)[self.profil.current()]

    def profil_gewaehlt(self):
        pid = self.profil_id()
        text = PROFILE[pid]["info"]
        start = self.c["einsteiger_start"] if self.c["profil"] == "einsteiger" else ""
        r = rhythmus({"profil": pid, "einsteiger_start": start, "arbeitsplatz": self.platz_id()})
        if r:
            text = f"Sitzen {r[0]} min → {'Aufstehen' if self.platz_id() == 'sitz' else 'Stehen'} {r[1]} min → Bewegen {r[2]} min.\n{text}"
        if pid == "einsteiger":
            text += "\nWochen 1 bis 4: " + ", ".join("-".join(map(str, e)) for e in EINSTEIGER)
        self.profil_text.config(text=text)
        for f in self.eigene_felder:
            f.state(["!disabled" if pid == "eigen" else "disabled"])
        self.zeige_hinweise()

    def zeige_hinweise(self):
        ex_on, stand_on = self.v["ex_on"].get(), self.v["stand_on"].get()
        try:
            if self.profil_id() == "eigen":
                an = [self.app.uebungen[k]["dauer"] for k, x in self.exv.items() if x.get()]
                mittel = sum(an) / len(an) / 60 if an else 0
                si, st, ei = (int(self.v[k].get()) for k in ("stand_interval", "stand_duration", "ex_interval"))
                h = hinweise(si, st, 60 / ei * mittel, stand_on, ex_on) if min(si, st, ei) > 0 else []
            else:
                # Voreinstellungen bringen ihre Einordnung im Text mit; hier zählt nur, was abgeschaltet ist
                h = hinweise(45, 10, 5, stand_on, ex_on)
        except ValueError:
            h = []
        self.hinweis.config(text="\n".join("ⓘ " + x for x in h))

    def tab_uebungen(self, t):
        sf = ttk.Frame(t)
        sf.pack(anchor="w")
        self.v["sprechen"] = tk.BooleanVar(value=self.c["sprechen"])
        hat = sprache.deutsche_stimme() or os.path.isdir(os.path.join(DATEN_DIR, sprache.ORDNER))
        ttk.Checkbutton(sf, text="Anweisungen während der Übung sprechen", variable=self.v["sprechen"],
                        state="normal" if hat else "disabled").pack(side="left")
        ttk.Button(sf, text="Probe", command=self.sprechprobe).pack(side="left", padx=10)
        if not hat:
            self.absatz(t, text="Dafür fehlt eine deutsche Windows-Stimme. Sie lässt sich unter Windows-Einstellungen → "
                                "Zeit und Sprache → Sprache & Region → Deutsch → Sprachoptionen nachinstallieren.").pack(
                anchor="w", pady=(4, 0))
        ttk.Separator(t).pack(fill="x", pady=12)
        ttk.Label(t, text="Diese Übungen vorschlagen:", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.exv = {}
        gitter = ttk.Frame(t)
        gitter.pack(anchor="w", pady=4)
        regionen = {}
        for k, u in self.app.uebungen.items():
            regionen.setdefault(u.get("region") or "Sonstige", []).append((k, u))
        spalten, hoehe = (ttk.Frame(gitter), ttk.Frame(gitter)), [0, 0]
        for s in spalten:
            s.pack(side="left", anchor="n", padx=(0, 16))
        for region, liste in regionen.items():
            i = hoehe.index(min(hoehe))
            hoehe[i] += len(liste) + 1.4
            ttk.Label(spalten[i], text=region, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(6, 0))
            for k, u in liste:
                self.exv[k] = tk.BooleanVar(value=self.c["exercises"].get(k, True))
                kurz = {"sitzen": "Sitzen", "stehen": "Stehen", "beides": "Sitzen/Stehen"}[u["haltung"]]
                ttk.Checkbutton(spalten[i], text=f"{u['name']} · {kurz}", variable=self.exv[k]).pack(anchor="w")
        allf = ttk.Frame(t)
        allf.pack(anchor="w", pady=(8, 0))
        ttk.Button(allf, text="Alle", command=lambda: [x.set(True) for x in self.exv.values()]).pack(side="left")
        ttk.Button(allf, text="Keine", command=lambda: [x.set(False) for x in self.exv.values()]).pack(side="left", padx=6)

    def tab_allgemein(self, t):
        ttk.Label(t, text="Arbeitszeit von / bis (HH:MM)").grid(row=0, column=0, sticky="w", pady=4)
        for i, k in enumerate(("work_start", "work_end"), 1):
            self.v[k] = tk.StringVar(value=self.c[k])
            ttk.Entry(t, textvariable=self.v[k], width=6).grid(row=0, column=i, padx=6, sticky="w")
        ttk.Label(t, text="Arbeitstage").grid(row=1, column=0, sticky="w", pady=4)
        dayf = ttk.Frame(t)
        dayf.grid(row=1, column=1, columnspan=3, sticky="w")
        self.dayv = []
        for i, d in enumerate(DAYS):
            var = tk.BooleanVar(value=i in self.c["work_days"])
            self.dayv.append(var)
            ttk.Checkbutton(dayf, text=d, variable=var).pack(side="left")
        self.spin(t, 2, "Abwesend → Timer neu ab", "idle_reset", "Minuten")
        self.spin(t, 3, "„Später“ verschiebt um", "snooze", "Minuten")
        self.check(t, 4, "Mit Windows starten", "autostart")
        self.check(t, 5, "Tracker-Widget anzeigen", "widget")
        self.updates = tk.BooleanVar(value=self.c["updates"] == "ja")
        ttk.Checkbutton(t, variable=self.updates, text="Täglich nach Updates suchen (überträgt deine IP-Adresse an "
                                                       "GitHub)").grid(row=6, column=0, columnspan=4, sticky="w", pady=3)

    def tab_statistik(self, t):
        self.stat_tab = t
        self.zeichne_statistik()

    def zeichne_statistik(self):
        t, st = self.stat_tab, self.app.stat
        for c in t.winfo_children():
            c.destroy()
        tag = st.tag()
        ttk.Label(t, text="Heute", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        an = Statistik.anteile(tag)
        b, h = int(440 * self.px), int(26 * self.px)
        cv = tk.Canvas(t, width=b, height=h, highlightthickness=0, bg="#e6e9ec")
        cv.pack(anchor="w", pady=6)
        x = 0
        for k in FARBEN:
            n = x + an[k] * b
            if n > x:
                cv.create_rectangle(x, 0, n, h, fill=FARBEN[k], outline="white")
            x = n
        leg = ttk.Frame(t)
        leg.pack(anchor="w")
        for k, f in FARBEN.items():
            ttk.Label(leg, text="■", foreground=f).pack(side="left")
            ttk.Label(leg, text=f"{k.capitalize()} {an[k] * 100:.0f} % ({tag[k] / 60:.0f} min)").pack(
                side="left", padx=(2, 12))
        ttk.Label(t, text=f"Erledigt: {tag['stand']} Stehpausen, {tag['ex']} Bewegungspausen").pack(anchor="w", pady=(8, 0))
        taten = [(name.split(" (")[0], tag[f"tat_{k}"]) for k, (name, _) in TATEN.items() if tag[f"tat_{k}"]]
        if taten:
            n = sum(x for _, x in taten)
            zusatz = f" · Pause im Sitzen {tag['pause'] / 60:.0f} min" if tag["pause"] else ""
            self.absatz(t, text=f"Selbst aufgestanden: {n}-mal{zusatz}\n" + " · ".join(
                f"{x}× {name}" for name, x in taten)).pack(anchor="w", pady=(4, 0))
        ziel = self.app.tagesziel()
        if ziel:
            ist = (tag["stehen"] + tag["bewegen"]) / 60
            ttk.Label(t, text=f"Tagesziel Stehen und Bewegen: {ist:.0f} von {ziel} min").pack(anchor="w", pady=(8, 2))
            ttk.Progressbar(t, length=b, maximum=ziel, value=min(ist, ziel)).pack(anchor="w")

        ttk.Label(t, text="Letzte 7 Tage", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(14, 4))
        ttk.Style(t).configure("Treeview", rowheight=int(22 * self.px))
        tab = ttk.Treeview(t, columns=("s", "t", "b", "p", "u"), height=7, selectmode="none")
        for c, titel, br in (("#0", "Tag", 95), ("s", "Sitzen", 70), ("t", "Stehen", 70), ("b", "Bewegen", 75),
                             ("p", "Stehp.", 60), ("u", "Beweg.", 65)):
            tab.heading(c, text=titel)
            tab.column(c, width=int(br * self.px), anchor="w" if c == "#0" else "e", stretch=False)
        for i in range(7):
            d = dt.date.today() - dt.timedelta(days=i)
            w = st.tage.get(d.isoformat())
            werte = ("–",) * 5 if not w else (*(f"{w[k] / 60:.0f} min" for k in FARBEN), w["stand"], w["ex"])
            tab.insert("", "end", text=f"{DAYS[d.weekday()]} {d:%d.%m.}", values=werte)
        tab.pack(anchor="w")
        self.absatz(t, text="Schätzung: Die App misst keine Körperhaltung. Stehen und Bewegen zählen, solange der "
                            "Countdown läuft, dazu selbst eingetragene Zeiten. Sitzen ist die übrige aktive Zeit am PC. Alles bleibt auf diesem "
                            "Rechner.").pack(anchor="w", pady=(8, 0))
        ttk.Button(t, text="Aktualisieren", command=self.zeichne_statistik).pack(anchor="w", pady=(8, 0))

    def tab_info(self, t):
        ttk.Label(t, text=f"{APP} {VERSION}", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Button(t, text="Jetzt nach Updates suchen", command=lambda: self.app.update.suche(True)).pack(
            anchor="w", pady=(6, 0))
        self.absatz(t, text=GESUNDHEIT).pack(anchor="w", pady=(6, 10))
        ttk.Label(t, text="Quellen", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        for name, url in QUELLEN:
            x = ttk.Label(t, text=name, foreground="#0b5cad", cursor="hand2")
            x.pack(anchor="w")
            x.bind("<Button-1>", lambda e, u=url: webbrowser.open(u))
        bf = ttk.Frame(t)
        bf.pack(anchor="w", pady=(10, 0))
        for text, datei in (("Quellen im Detail", "QUELLEN.md"), ("Lizenzen", "LIZENZEN.md"),
                            ("Nutzung", "LICENSE")):
            ttk.Button(bf, text=text, command=lambda d=datei, x=text: self.zeige_datei(x, d)).pack(side="left", padx=(0, 6))
        bf = ttk.Frame(t)
        bf.pack(anchor="w", pady=(6, 0))
        ttk.Button(bf, text="Lizenztexte", command=self.lizenztexte).pack(side="left", padx=(0, 6))
        ttk.Button(bf, text="Datenordner öffnen", command=self.datenordner).pack(side="left")

    def tab_impressum(self, t):
        ttk.Label(t, image=logo(self.fenster, 240)).pack(anchor="w", pady=(0, 8))
        for titel, text in IMPRESSUM:
            ttk.Label(t, text=titel, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 2))
            self.absatz(t, text=text).pack(anchor="w")

    def zeige_datei(self, titel, datei):
        try:
            with open(ressource(datei), encoding="utf-8") as f:
                inhalt = f.read()
        except OSError as e:
            inhalt = str(e)
        w = tk.Toplevel(self.fenster)
        w.title(titel)
        txt = tk.Text(w, width=100, height=32, wrap="word", font=("Segoe UI", 10), padx=12, pady=10)
        sb = ttk.Scrollbar(w, command=txt.yview)
        txt.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", inhalt)
        txt.config(state="disabled")

    def sprechprobe(self):
        if not sprache.stimme.sprich("Kopf langsam zur Schulter neigen und halten"):
            messagebox.showinfo(APP, "Es ist keine deutsche Stimme verfügbar.", parent=self.fenster)

    @staticmethod
    def lizenztexte():
        ziel = os.path.join(DATEN_DIR, "lizenzen")
        try:
            shutil.copytree(ressource("lizenzen"), ziel, dirs_exist_ok=True)
            os.startfile(ziel)
        except OSError as err:
            messagebox.showerror(APP, f"Die Lizenztexte lassen sich nicht öffnen:\n{err}")

    @staticmethod
    def datenordner():
        os.makedirs(DATEN_DIR, exist_ok=True)
        os.startfile(DATEN_DIR)

    # ----- Speichern -----
    def speichern(self):
        c, v, w = self.c, self.v, self.fenster
        new = dict(c)
        for k, name in ZAHLEN.items():
            lo, hi = GRENZEN[k]
            try:
                new[k] = int(v[k].get())
                if not lo <= new[k] <= hi:
                    raise ValueError
            except ValueError:
                messagebox.showerror(APP, f"„{name}“: bitte eine Zahl von {lo} bis {hi} eingeben.", parent=w)
                return
        try:
            s, e = parse_hm(v["work_start"].get()), parse_hm(v["work_end"].get())
            if s >= e:
                raise ValueError
        except ValueError:
            messagebox.showerror(APP, "Bitte gültige Uhrzeiten eingeben (HH:MM, Beginn vor Ende).", parent=w)
            return
        for k in ("stand_on", "ex_on", "stand_exercise", "nachholen", "autostart", "widget", "sprechen"):
            new[k] = v[k].get()
        new["work_start"], new["work_end"] = f"{s:%H:%M}", f"{e:%H:%M}"
        new["work_days"] = [i for i, x in enumerate(self.dayv) if x.get()]
        new["exercises"] = {k: x.get() for k, x in self.exv.items()}
        if new["ex_on"] and not any(new["exercises"].values()):
            messagebox.showerror(APP, "Mindestens eine Übung auswählen oder Übungen deaktivieren.", parent=w)
            return
        new["profil"] = self.profil_id()
        new["arbeitsplatz"] = self.platz_id()
        if self.updates.get() or c["updates"]:  # ohne Antwort bleibt die Frage offen
            new["updates"] = "ja" if self.updates.get() else "nein"
        if new["profil"] == "einsteiger" and c["profil"] != "einsteiger":
            new["einsteiger_start"] = dt.date.today().isoformat()
        try:
            if new["autostart"] or c["autostart"]:
                set_autostart(new["autostart"])
        except OSError as err:
            messagebox.showwarning(APP, f"Autostart konnte nicht gesetzt werden:\n{err}", parent=w)
        try:
            save_cfg(new)
        except OSError as err:
            messagebox.showerror(APP, f"Speichern fehlgeschlagen:\n{err}", parent=w)
            return
        self.app.cfg = new
        self.app.reset_timers(dt.datetime.now())
        self.app.zeige_widget()
        self.app.icon.update_menu()
        self.schliessen()
