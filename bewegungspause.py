"""Bewegungspause – erinnert im Hintergrund an Stehpausen und kurze Bewegungsübungen (Windows-Tray-App)."""
import ctypes
import datetime as dt
import os
import queue
import sys
import time
import tkinter as tk
from tkinter import messagebox, ttk

import pystray
from PIL import Image, ImageDraw, ImageTk

import aktualisierung
import arbeitsplatz
import aufstehen
import einstellungen
import uebungen
from fenster import Hinweis, beep, mittig
from konfig import APP, CFG_FILE, IS_WIN, TEST_DIR, VERSION, load_cfg, mins, parse_hm, rhythmus, save_cfg, sitzdauer
from statistik import Statistik
from widget import Widget

STEHEN_MAX = 20     # Minuten; VBG: keine Haltung länger als 20 min


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def idle_seconds():
    """Sekunden seit der letzten Maus-/Tastatureingabe."""
    if not IS_WIN:
        return 0
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(lii)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0
    return ((ctypes.windll.kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF) / 1000


_mutex = None


def single_instance(warten=0):
    """False, wenn die App schon läuft. warten: Sekunden, die eine alte Version zum Beenden bekommt."""
    global _mutex
    if not IS_WIN:
        return True
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype, k32.CloseHandle.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    ende = time.monotonic() + warten
    while True:
        _mutex = k32.CreateMutexW(None, False, "Local\\Bewegungspause" + ("-Test" if TEST_DIR else ""))
        if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
            return True
        k32.CloseHandle(_mutex)
        if time.monotonic() >= ende:
            return False
        time.sleep(.5)


def selbsttest(version):
    """Probelauf vor einem Update: Startet die Datei hier, und ist es die erwartete Version?"""
    try:
        import ssl
        ssl.create_default_context()
        alle, fehler = uebungen.laden()
        tk.Tk().destroy()
        make_icon()
        return 0 if version == VERSION and alle else 1
    except Exception:
        return 1


def melde_fehler(e):
    if sys.stderr:  # in der .exe gibt es keine Konsole
        print("Fehler:", repr(e), file=sys.stderr)


def make_icon():
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, 62, 62), fill=(34, 160, 90))
    w = (255, 255, 255)
    d.ellipse((26, 9, 38, 21), fill=w)                 # Kopf
    d.line((32, 21, 32, 40), fill=w, width=5)          # Körper
    d.line((18, 24, 32, 29, 46, 24), fill=w, width=4)  # Arme
    d.line((32, 40, 23, 54), fill=w, width=5)          # Beine
    d.line((32, 40, 41, 54), fill=w, width=5)
    return img


class App:
    def __init__(self):
        self.first_run = not os.path.exists(CFG_FILE)
        self.uebungen, self.uebungs_fehler = uebungen.laden()
        self.cfg = load_cfg(self.uebungen)
        self.stat = Statistik()
        self.q = queue.Queue()
        self.quitting = False
        self.paused_until = None
        self.popup = None
        self.settings_win = None
        self.widget = None
        self.update = aktualisierung.Aktualisierung(self)
        self.gang = None             # läuft, während man vom Platz weg ist
        self.stehen_seit = None      # „Ich arbeite im Stehen“
        self.steh_hinweis, self.steh_fenster = None, None
        self.nach_stehpause = False  # Übung direkt nach einer Stehpause: man steht noch
        self.last_ex = None
        self.next = {}
        self.schritt = "stand"       # nächster Schritt im Rhythmus der Voreinstellung
        self.ticks = 0
        self.letzter_tick = None
        self.reset_timers(dt.datetime.now())

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(APP)
        self.fenster_symbol = ImageTk.PhotoImage(make_icon(), master=self.root)
        self.root.iconphoto(True, self.fenster_symbol)
        self.icon = pystray.Icon(APP, make_icon(), APP, menu=self.build_menu())

    # ----- Tray-Menü (läuft in eigenem Thread → Aktionen über Queue an Tk) -----
    def build_menu(self):
        M = pystray.MenuItem

        def post(fn):
            return lambda icon, item: self.q.put(fn)

        return pystray.Menu(
            M(lambda item: self.status_text(), lambda icon, item: None, enabled=False),
            pystray.Menu.SEPARATOR,
            M(lambda item: "Bin wieder da" if self.gang else "Ich verlasse den Arbeitsplatz", post(self.gang_umschalten)),
            M(lambda item: "Ich setze mich wieder" if self.stehen_seit else "Ich arbeite im Stehen",
              post(self.stehen_umschalten), visible=lambda item: not self.gang),
            M("Stehpause jetzt", post(lambda: self.show("stand"))),
            M("Übung jetzt", post(lambda: self.show("ex"))),
            M(lambda item: "Fortsetzen" if self.is_paused() else "1 Stunde pausieren", post(self.toggle_pause)),
            M("Tagesstatistik", post(lambda: einstellungen.oeffnen(self, "statistik"))),
            M("Einstellungen", post(lambda: einstellungen.oeffnen(self)), default=True),
            M("Tracker-Widget", post(self.widget_umschalten), checked=lambda item: self.cfg["widget"]),
            M("Arbeitsplatz einstellen", post(lambda: arbeitsplatz.Anleitung(self))),
            M("Selbstcheck Arbeitsplatz", post(lambda: arbeitsplatz.Selbstcheck(self))),
            M("Bedienungsanleitung", post(einstellungen.anleitung)),
            pystray.Menu.SEPARATOR,
            M("Beenden", post(self.quit)),
        )

    def status_text(self):
        if self.gang:
            return f"Unterwegs seit {self.gang.start:%H:%M}"
        if self.stehen_seit:
            return f"Im Stehen seit {self.stehen_seit:%H:%M}"
        if self.is_paused():
            return f"Pausiert bis {self.paused_until:%H:%M}"
        if not self.in_work_time():
            return "Außerhalb der Arbeitszeit"
        namen = {"stand": "Stehpause", "ex": "Übung"}
        if self.rhythmus():
            s = self.naechster_schritt()
            return f"{namen[s]} {self.next['zyklus']:%H:%M}" if s else "Alle Erinnerungen aus"
        parts = [f"{namen[k]} {self.next[k]:%H:%M}" for k in ("stand", "ex") if self.enabled(k)]
        return " · ".join(parts) or "Alle Erinnerungen aus"

    # ----- Zustand -----
    def rhythmus(self):
        return rhythmus(self.cfg)

    def arbeitsplatz(self):
        return self.cfg["arbeitsplatz"] or "tisch"

    @staticmethod
    def jetzt():
        return dt.datetime.now()

    def tagesziel(self):
        """Minuten; 0, wenn abgeschaltet oder ohne Steharbeitsplatz nicht sinnvoll."""
        return 0 if self.arbeitsplatz() == "sitz" else self.cfg["tagesziel"]

    def naechste_erinnerung(self):
        """(Art, Zeitpunkt) der nächsten Erinnerung oder None."""
        if self.rhythmus():
            s = self.naechster_schritt()
            return (s, self.next["zyklus"]) if s else None
        offen = [(k, self.next[k]) for k in ("stand", "ex") if self.enabled(k) and not self.limit_reached(k)]
        return min(offen, key=lambda x: x[1], default=None)

    def sichere_cfg(self):
        try:
            save_cfg(self.cfg)
        except OSError as e:
            melde_fehler(e)

    def zeige_widget(self):
        """Widget passend zur Einstellung öffnen oder schließen."""
        if self.cfg["widget"] and not self.widget:
            self.widget = Widget(self)
        elif not self.cfg["widget"] and self.widget:
            self.widget.w.destroy()
            self.widget = None

    def widget_umschalten(self):
        self.cfg["widget"] = not self.cfg["widget"]
        if self.settings_win:
            self.settings_win.v["widget"].set(self.cfg["widget"])
        self.sichere_cfg()
        self.zeige_widget()
        self.icon.update_menu()

    def sitzdauer(self):
        return sitzdauer(self.cfg, self.stat.tag())

    def stehdauer(self):
        r = self.rhythmus()
        return r[1] if r else self.cfg["stand_duration"]

    def folgt_bewegung(self):
        return bool(self.rhythmus()) and self.enabled("ex")

    def naechster_schritt(self):
        """Nächster aktiver Schritt im Rhythmus; None, wenn alles aus ist."""
        if self.enabled(self.schritt):
            return self.schritt
        anderer = "ex" if self.schritt == "stand" else "stand"
        return anderer if self.enabled(anderer) else None

    def is_paused(self):
        return self.paused_until is not None and dt.datetime.now() < self.paused_until

    def toggle_pause(self):
        self.paused_until = None if self.is_paused() else dt.datetime.now() + mins(60)
        self.icon.update_menu()

    def in_work_time(self):
        now = dt.datetime.now()
        if now.weekday() not in self.cfg["work_days"]:
            return False
        return parse_hm(self.cfg["work_start"]) <= now.time() < parse_hm(self.cfg["work_end"])

    def passende_uebungen(self, haltung=None):
        """Eingeschaltete Übungen; mit haltung nur solche, die so ausführbar sind."""
        return [k for k, on in self.cfg["exercises"].items()
                if on and (not haltung or self.uebungen[k]["haltung"] in (haltung, "beides"))]

    def haltung(self):
        return "stehen" if self.stehen_seit or self.nach_stehpause else "sitzen"

    def uebungs_pool(self):
        """Übungen für die jetzige Haltung; passt keine, alle eingeschalteten."""
        return self.passende_uebungen(self.haltung()) or self.passende_uebungen()

    def enabled(self, kind):
        if kind == "ex":
            return self.cfg["ex_on"] and bool(self.passende_uebungen())
        return self.cfg["stand_on"]

    def limit_reached(self, kind):
        mx = self.cfg[f"{kind}_max"]
        return mx > 0 and self.stat.tag()[kind] >= mx

    def reset_timers(self, now):
        r = self.rhythmus()
        self.schritt, self.nach_stehpause = "stand", False
        self.next["zyklus"] = now + mins(self.sitzdauer() if r else 0)
        self.next["stand"] = now + mins(self.cfg["stand_interval"])
        self.next["ex"] = now + mins(self.cfg["ex_interval"])

    # ----- Hauptschleife -----
    def tick(self):
        while not self.q.empty():
            try:
                self.q.get_nowait()()
            except Exception as e:
                melde_fehler(e)
        if self.quitting:
            self.stat.speichern()
            self.icon.stop()
            self.root.destroy()
            return
        try:
            self.check()
            if self.widget:
                self.widget.aktualisieren()
            self.update.takt(dt.datetime.now())
            arbeitsplatz.erinnern(self, dt.date.today())
        except Exception as e:  # App soll im Hintergrund nie abstürzen
            melde_fehler(e)
        self.root.after(1000, self.tick)

    def zaehle_zeit(self, now, abwesend):
        """Ordnet die Zeit seit dem letzten Tick Sitzen, Stehen oder Bewegen zu."""
        sek = (now - self.letzter_tick).total_seconds() if self.letzter_tick else 0
        self.letzter_tick = now
        sek = max(0, min(sek, 5))  # Ruhezustand nicht mitzählen
        if self.gang:
            return  # wird nach der Rückkehr zugeordnet
        if self.popup and self.popup.laeuft:
            self.stat.zeit("stehen" if self.popup.kind == "stand" else "bewegen", sek)
        elif not abwesend and not self.is_paused() and self.in_work_time():
            self.stat.zeit("stehen" if self.stehen_seit else "sitzen", sek)

    def check(self):
        now = dt.datetime.now()
        leerlauf = idle_seconds()
        abwesend = leerlauf >= self.cfg["idle_reset"] * 60
        self.zaehle_zeit(now, abwesend)
        self.ticks += 1
        if self.ticks % 15 == 0:
            self.icon.update_menu()
        if self.ticks % 60 == 0:
            self.stat.speichern()
        if self.gang:
            self.gang.pruefe(now, leerlauf)
            return
        if self.stehen_seit and self.stehen_seit.date() != now.date():
            self.stehen_seit = None   # über Nacht vergessen
        if self.popup:
            # Unbeantwortet und niemand da: Fenster schließen, sonst blockiert es alle weiteren Erinnerungen
            if abwesend and not self.popup.laeuft and not self.popup.fertig:
                self.schliesse_popup()
                self.reset_timers(now)
            return
        if self.is_paused() or not self.in_work_time() or abwesend:
            self.reset_timers(now)  # Abwesenheit/Pause zählt als Unterbrechung → Timer neu
            return
        if self.stehen_seit:      # wer im Stehen arbeitet, bekommt keine Pausen, nur den Hinweis
            if now >= self.steh_hinweis and not self.steh_fenster:
                self.zeige_steh_hinweis(now)
            return
        r = self.rhythmus()
        if r:
            s = self.naechster_schritt()
            if s and now >= self.next["zyklus"]:
                self.show(s, r[2] * 60 if s == "ex" else 0)
            return
        for kind in ("stand", "ex"):
            if self.enabled(kind) and now >= self.next[kind] and not self.limit_reached(kind):
                self.show(kind)
                return

    # ----- Erinnerungsfenster -----
    def gang_umschalten(self):
        """„Ich verlasse den Arbeitsplatz“ und „Bin wieder da“."""
        if self.gang:
            self.gang.frage(self.jetzt())
            return
        if self.popup:
            if self.popup.laeuft:     # diese Zeit zählt schon
                self.popup.w.lift()
                return
            self.schliesse_popup()
        self.schliesse_steh_hinweis()
        self.stehen_seit = None    # die Zeit im Stehen ist schon gezählt
        self.gang = aufstehen.Aufstehen(self, self.jetzt())
        self.icon.update_menu()

    def stehen_umschalten(self):
        """„Ich arbeite im Stehen“ und „Ich setze mich wieder“."""
        if self.gang:
            return
        now = self.jetzt()
        if self.stehen_seit:
            self.hinsetzen()
            return
        if self.popup and not self.popup.laeuft:
            self.schliesse_popup()
        self.stehen_seit, self.steh_hinweis = now, now + mins(STEHEN_MAX)
        self.icon.update_menu()

    def hinsetzen(self):
        self.schliesse_steh_hinweis()
        self.stehen_seit = None
        self.reset_timers(self.jetzt())   # die Sitzzeit beginnt von vorn
        self.icon.update_menu()

    def zeige_steh_hinweis(self, now):
        w = self.steh_fenster = tk.Toplevel(self.root)
        w.title(APP)
        w.resizable(False, False)
        w.attributes("-topmost", True)

        def later():
            self.schliesse_steh_hinweis()
            self.steh_hinweis = self.jetzt() + mins(self.cfg["snooze"])
        w.protocol("WM_DELETE_WINDOW", later)
        f = ttk.Frame(w, padding=20)
        f.pack()
        m = int((now - self.stehen_seit).total_seconds() // 60)
        ttk.Label(f, text=f"Du stehst seit {m} Minuten", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(f, text=f"Die VBG empfiehlt, keine Haltung länger als {STEHEN_MAX} Minuten beizubehalten.\n"
                          "Setz dich wieder oder geh ein paar Schritte.", justify="left").pack(anchor="w", pady=(6, 14))
        ttk.Button(f, text="Ich setze mich wieder", command=self.hinsetzen).pack(side="left")
        ttk.Button(f, text=f"Noch stehen bleiben ({self.cfg['snooze']} min)", command=later).pack(side="left", padx=6)
        mittig(w)
        beep()

    def schliesse_steh_hinweis(self):
        if self.steh_fenster:
            self.steh_fenster.destroy()
            self.steh_fenster = None

    def gang_fertig(self, tat, sekunden):
        self.gang = None
        self.stat.gang(tat, sekunden)
        self.stat.speichern()
        if sekunden >= aufstehen.NEU_AB * 60:
            self.reset_timers(self.jetzt())
        self.icon.update_menu()

    def show(self, kind, kette=0):
        if self.gang:
            self.gang.frage(self.jetzt())
            return
        if self.popup:
            self.popup.w.lift()
            return
        if kind == "ex" and not self.passende_uebungen():
            messagebox.showinfo(APP, "Keine Übungen ausgewählt (Einstellungen → Übungen).")
            return
        self.popup = Hinweis(self, kind, kette)

    def schliesse_popup(self):
        if self.popup:
            self.popup.zerstoeren()
            self.popup = None

    def finish(self, kind, result):
        self.schliesse_popup()
        now = dt.datetime.now()
        if result == "done":
            self.stat.pause(kind)
            self.stat.speichern()
        r = self.rhythmus()
        if r:
            if result == "snooze":
                self.schritt, self.next["zyklus"] = kind, now + mins(self.cfg["snooze"])
            elif kind == "stand" and result == "done" and self.enabled("ex"):
                self.schritt, self.next["zyklus"] = "ex", now   # direkt weiter mit Bewegen
                self.nach_stehpause = True
            else:
                self.schritt, self.next["zyklus"] = "stand", now + mins(self.sitzdauer())
                self.nach_stehpause = False
        else:
            if result == "snooze":
                self.next[kind] = now + mins(self.cfg["snooze"])
            else:
                self.next[kind] = now + mins(self.cfg[f"{kind}_interval"])
            other = "ex" if kind == "stand" else "stand"
            self.next[other] = max(self.next[other], now + mins(2))  # nicht direkt hintereinander
        self.icon.update_menu()

    def quit(self):
        self.quitting = True

    def start_hinweise(self):
        if self.uebungs_fehler:
            messagebox.showwarning(APP, "Diese Übungen konnte ich nicht laden:\n\n" + "\n".join(self.uebungs_fehler))
        if not self.cfg["arbeitsplatz"]:
            einstellungen.frage_arbeitsplatz(self, self.first_run)
        arbeitsplatz.einmal(self)
        self.zeige_widget()
        aktualisierung.raeume_auf(self)
        if self.cfg["arbeitsplatz"] and not self.cfg["updates"]:
            self.cfg["updates"] = "ja" if messagebox.askyesno(APP, aktualisierung.FRAGE) else "nein"
            self.sichere_cfg()

    def run(self):
        self.icon.run_detached()
        if self.first_run:
            save_cfg(self.cfg)
        self.root.after(800, self.start_hinweise)
        self.root.after(1000, self.tick)
        self.root.mainloop()


if __name__ == "__main__":
    if "--selbsttest" in sys.argv:
        sys.exit(selbsttest(sys.argv[-1]))
    if IS_WIN:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    if not single_instance(30 if "--nach-update" in sys.argv else 0):
        # 0x40040: Infosymbol, im Vordergrund
        ctypes.windll.user32.MessageBoxW(None, "Bewegungspause läuft bereits. Du findest sie als grünes Symbol unten "
                                         "rechts neben der Uhr, eventuell hinter dem Pfeil ^.\n\nFür eine neue Version "
                                         "dort zuerst mit Rechtsklick → Beenden schließen, dann neu starten.",
                                         APP, 0x40040)
        sys.exit(0)
    App().run()
