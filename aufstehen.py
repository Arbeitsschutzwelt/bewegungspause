"""Selbst aufgestanden: misst die Zeit und fragt danach, was man gemacht hat."""
import datetime as dt
import tkinter as tk
from tkinter import messagebox, ttk

from konfig import APP, TATEN

LEERLAUF = 30        # Sekunden ohne Eingabe, ab denen die nächste Eingabe als Rückkehr gilt
NEU_AB = 2           # Minuten, ab denen die Sitzzeit neu beginnt (eigene Festlegung)
MAX_MIN = 240


class Aufstehen:
    """Ein Gang vom Platz weg, vom Klick auf „Ich verlasse den Arbeitsplatz“ bis zur Auswahl."""

    def __init__(self, app, jetzt):
        self.app, self.start, self.ende = app, jetzt, None
        self.war_weg, self.w = False, None

    def minuten(self, jetzt):
        return int((jetzt - self.start).total_seconds() // 60)

    def pruefe(self, jetzt, leerlauf):
        """Jede Sekunde: Wer länger nichts bedient hat und dann wieder tippt, ist zurück."""
        if self.w:
            return
        if jetzt.date() != self.start.date():
            self.app.gang = None      # über Nacht vergessen
        elif leerlauf >= LEERLAUF:
            self.war_weg = True
        elif self.war_weg:
            self.frage(jetzt - dt.timedelta(seconds=leerlauf))

    def frage(self, jetzt):
        if self.w:
            self.w.lift()
            return
        self.ende = jetzt
        sek = min(MAX_MIN * 60, max(1, (jetzt - self.start).total_seconds()))
        vorgabe = str(max(1, round(sek / 60)))
        w = self.w = tk.Toplevel(self.app.root)
        w.title(APP)
        w.resizable(False, False)
        w.attributes("-topmost", True)
        w.protocol("WM_DELETE_WINDOW", self.weiter)
        f = ttk.Frame(w, padding=20)
        f.pack()
        ttk.Label(f, text="Willkommen zurück!", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        z = ttk.Frame(f)
        z.pack(anchor="w", pady=(8, 12))
        ttk.Label(z, text="Du warst").pack(side="left")
        self.min = tk.StringVar(value=vorgabe)
        ttk.Spinbox(z, from_=1, to=MAX_MIN, textvariable=self.min, width=5).pack(side="left", padx=6)
        ttk.Label(z, text="Minuten unterwegs (gemessen, änderbar).").pack(side="left")
        ttk.Label(f, text="Was hast du gemacht?", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 4))

        def waehle(tat):
            try:
                m = int(self.min.get())
                if not 1 <= m <= MAX_MIN:
                    raise ValueError
            except ValueError:
                messagebox.showerror(APP, f"Bitte eine Zahl von 1 bis {MAX_MIN} Minuten eingeben.", parent=w)
                return
            self.schliesse()
            self.app.gang_fertig(tat, sek if self.min.get() == vorgabe else m * 60)

        for tat, (name, art) in TATEN.items():
            ttk.Button(f, text=name, width=44, command=lambda t=tat: waehle(t)).pack(fill="x", pady=2)
        ttk.Label(f, text="Das Sitzen in der Pause zählt nicht zum Tagesziel.", foreground="#5b6670").pack(anchor="w", pady=(4, 0))
        u = ttk.Frame(f)
        u.pack(fill="x", pady=(12, 0))
        ttk.Button(u, text="Noch unterwegs", command=self.weiter).pack(side="left")
        ttk.Button(u, text="Nicht zählen", command=self.verwerfen).pack(side="left", padx=6)
        w.update_idletasks()
        w.geometry(f"+{max(0, w.winfo_screenwidth() - w.winfo_reqwidth() - 30)}"
                   f"+{max(0, w.winfo_screenheight() - w.winfo_reqheight() - 90)}")
        w.lift()

    def schliesse(self):
        if self.w:
            self.w.destroy()
            self.w = None

    def weiter(self):
        self.schliesse()
        self.war_weg = False

    def verwerfen(self):
        self.schliesse()
        self.app.gang = None
        self.app.icon.update_menu()
