"""Updates über GitHub: suchen, laden, prüfen, austauschen. Ohne Zustimmung oder Klick gibt es keinen Netzzugriff."""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
import webbrowser
from tkinter import messagebox, ttk

from konfig import APP, VERSION

API = "https://api.github.com/repos/Arbeitsschutzwelt/bewegungspause/releases/latest"
DOWNLOAD = "https://github.com/Arbeitsschutzwelt/bewegungspause/releases/download/"
SEITE = "https://github.com/Arbeitsschutzwelt/bewegungspause/releases/latest"
SICHER = "https://"
DATEI = "Bewegungspause.exe"
MAX_BYTES = 200_000_000
FRAGE = ("Darf die App einmal täglich bei GitHub nach einer neuen Version suchen?\n\n"
         "Dabei wird deine IP-Adresse an GitHub übertragen. Installiert wird nur, wenn du zustimmst. Du kannst das "
         "unter Einstellungen → Allgemein jederzeit ändern.")


class UpdateFehler(Exception):
    """Text ist für den Benutzer bestimmt."""


def ist_exe():
    return bool(getattr(sys, "frozen", False))


# ----- Netz und Prüfung (ohne Oberfläche) -----
def teile(version):
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)", str(version).strip())
    if not m:
        raise UpdateFehler(f"Unbekannte Versionsangabe: {version}")
    z = [int(x) for x in m[1].split(".")]
    while z and z[-1] == 0:
        z.pop()
    return z


def ist_neuer(version, als=VERSION):
    return teile(version) > teile(als)


def _oeffne(url, zeit=20):
    if not url.startswith(SICHER):
        raise UpdateFehler("Unsichere Adresse abgelehnt.")
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": APP}), timeout=zeit)
    if not r.geturl().startswith(SICHER):  # Weiterleitung auf eine unverschlüsselte Adresse
        r.close()
        raise UpdateFehler("Unsichere Weiterleitung abgelehnt.")
    return r


def hole_version():
    """Neueste Veröffentlichung als dict; None, wenn es noch keine gibt."""
    try:
        with _oeffne(API) as r:
            d = json.loads(r.read(2_000_000))
        datei = next((a for a in d["assets"] if a["name"] == DATEI), None)
        if not datei:
            raise UpdateFehler("Die Veröffentlichung enthält keine Programmdatei.")
        teile(d["tag_name"])
        return {"version": d["tag_name"].lstrip("v"), "text": d.get("body") or "", "url": datei["browser_download_url"],
                "groesse": int(datei["size"]), "pruefsumme": datei.get("digest") or ""}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise UpdateFehler(f"GitHub antwortet mit Fehler {e.code}.") from e
    except (OSError, EOFError) as e:
        raise UpdateFehler("GitHub ist nicht erreichbar.") from e
    except (KeyError, TypeError, ValueError) as e:
        raise UpdateFehler("Die Antwort von GitHub ist unverständlich.") from e


def lade(neu, ziel, fortschritt=lambda anteil: None):
    """Lädt die Programmdatei nach ziel und prüft Herkunft, Größe und Prüfsumme."""
    if not neu["url"].startswith(DOWNLOAD):
        raise UpdateFehler("Die Datei liegt nicht im Repository von NAS.")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", neu["pruefsumme"]):
        raise UpdateFehler("Zur Datei fehlt die Prüfsumme.")
    if not 0 < neu["groesse"] <= MAX_BYTES:
        raise UpdateFehler("Die Dateigröße ist nicht plausibel.")
    h, n = hashlib.sha256(), 0
    try:
        with _oeffne(neu["url"], 60) as r, open(ziel, "wb") as f:
            while block := r.read(262_144):
                n += len(block)
                if n > neu["groesse"]:
                    break
                h.update(block)
                f.write(block)
                fortschritt(n / neu["groesse"])
        if n != neu["groesse"] or "sha256:" + h.hexdigest() != neu["pruefsumme"]:
            raise UpdateFehler("Die geladene Datei ist unvollständig oder verändert.")
    except PermissionError as e:
        loesche(ziel)
        raise UpdateFehler("Im Programmordner darf nicht geschrieben werden.") from e
    except OSError as e:
        loesche(ziel)
        raise UpdateFehler("Der Download ist abgebrochen.") from e
    except UpdateFehler:
        loesche(ziel)
        raise


# ----- Dateien tauschen -----
def loesche(pfad):
    try:
        os.remove(pfad)
        return True
    except OSError:
        return not os.path.exists(pfad)


def pfade(exe=None):
    """(Programm, neue Datei, alte Datei), alle im selben Ordner."""
    exe = exe or sys.executable
    stamm = os.path.splitext(exe)[0]
    return exe, stamm + ".neu.exe", stamm + ".alt.exe"


def umgebung():
    # Ohne das hielte sich die neue .exe für einen Teil der laufenden
    return {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}


def probelauf(datei, version, versuche=2, pause=5):
    """Zweiter Versuch, weil der Virenscanner eine frisch geladene Datei beim ersten Start blockieren kann."""
    for n in range(versuche):
        try:
            if subprocess.run([datei, "--selbsttest", version], env=umgebung(), timeout=120).returncode == 0:
                return
        except (OSError, subprocess.SubprocessError):
            pass
        if n + 1 < versuche:
            time.sleep(pause)
    loesche(datei)
    raise UpdateFehler("Die neue Version startet auf diesem Rechner nicht.")


def tausche(starte=subprocess.Popen, exe=None):
    """Setzt die neue Datei an die Stelle der laufenden und startet sie. Bei Fehlern bleibt die alte."""
    exe, neu, alt = pfade(exe)
    if not loesche(alt):
        raise UpdateFehler("Eine frühere Programmdatei ist noch gesperrt. Bitte den Rechner neu starten.")
    try:
        os.rename(exe, alt)  # eine laufende .exe lässt sich umbenennen, aber nicht überschreiben
    except OSError as e:
        raise UpdateFehler("Die Programmdatei lässt sich nicht ersetzen.") from e
    try:
        os.rename(neu, exe)
        starte([exe, "--nach-update"], env=umgebung())
    except OSError as e:
        if os.path.exists(exe):
            loesche(exe)
        os.rename(alt, exe)
        raise UpdateFehler("Die neue Version ließ sich nicht starten.") from e


# ----- Oberfläche -----
class Aktualisierung:
    def __init__(self, app):
        self.app = app
        self.beschaeftigt = False
        self.neu = None               # gefundene Version, die noch angezeigt werden soll
        self.w = None
        self.fruehestens = dt.datetime.now() + dt.timedelta(minutes=1)

    def takt(self, jetzt):
        """Jede Sekunde: täglich suchen, falls erlaubt, und Gefundenes zeigen, wenn es nicht stört."""
        app = self.app
        if self.neu and not self.w and not app.popup and not app.gang:
            self.zeige()
        if (app.cfg["updates"] == "ja" and not self.beschaeftigt and not self.w and jetzt >= self.fruehestens
                and app.cfg["updates_zuletzt"] != jetzt.date().isoformat()):
            self.fruehestens = jetzt + dt.timedelta(hours=1)  # bei Fehlern nicht ständig wiederholen
            self.suche()

    def im_hintergrund(self, arbeit, danach):
        self.beschaeftigt = True

        def lauf():
            try:
                erg, fehler = arbeit(), None
            except UpdateFehler as e:
                erg, fehler = None, str(e)
            except Exception as e:
                erg, fehler = None, f"Unerwarteter Fehler: {e}"

            def fertig():
                self.beschaeftigt = False
                danach(erg, fehler)
            self.app.q.put(fertig)
        threading.Thread(target=lauf, daemon=True).start()

    def suche(self, von_hand=False):
        if self.w:
            self.w.lift()
            return
        if not self.beschaeftigt:
            self.im_hintergrund(hole_version, lambda neu, fehler: self.gefunden(neu, fehler, von_hand))

    def gefunden(self, neu, fehler, von_hand):
        app = self.app
        if not fehler:
            app.cfg["updates_zuletzt"] = dt.date.today().isoformat()
            app.sichere_cfg()
        if neu and ist_neuer(neu["version"]) and (von_hand or neu["version"] != app.cfg["updates_aus"]):
            self.neu = neu
            if von_hand:
                self.zeige()
        elif von_hand:
            eltern = app.settings_win.fenster if app.settings_win else None
            messagebox.showinfo(APP, fehler or f"Du hast die neueste Version ({VERSION}).", parent=eltern)

    def zeige(self):
        neu, self.neu = self.neu, None
        w = self.w = tk.Toplevel(self.app.root)
        w.title(f"{APP} – neue Version")
        w.resizable(False, False)
        w.attributes("-topmost", True)
        w.protocol("WM_DELETE_WINDOW", self.schliesse)
        f = ttk.Frame(w, padding=20)
        f.pack()
        ttk.Label(f, text=f"Version {neu['version']} ist da", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(f, text=f"Installiert ist {VERSION}. Einstellungen und Statistik bleiben erhalten.").pack(
            anchor="w", pady=(4, 10))
        t = tk.Text(f, width=58, height=9, wrap="word", font=("Segoe UI", 10), padx=8, pady=6, relief="flat")
        t.insert("1.0", neu["text"].replace("\r", "").strip()[:4000] or "Keine Angaben zu den Änderungen.")
        t.config(state="disabled")
        t.pack()
        self.status = ttk.Label(f, text="")
        self.balken = ttk.Progressbar(f, length=100, maximum=1)
        self.leiste = ttk.Frame(f)
        self.leiste.pack(fill="x", pady=(12, 0))
        if ist_exe():
            spec = [("Aktualisieren", lambda: self.hole(neu))]
        else:
            spec = [("Seite öffnen", lambda: (webbrowser.open(SEITE), self.schliesse()))]
        self.knoepfe(spec + [("Später", self.schliesse), ("Diese Version auslassen", lambda: self.auslassen(neu))])
        w.update_idletasks()
        w.geometry(f"+{(w.winfo_screenwidth() - w.winfo_reqwidth()) // 2}"
                   f"+{(w.winfo_screenheight() - w.winfo_reqheight()) // 3}")
        w.lift()

    def knoepfe(self, spec):
        for c in self.leiste.winfo_children():
            c.destroy()
        for text, fn in spec:
            ttk.Button(self.leiste, text=text, command=fn).pack(side="left", padx=(0, 6))

    def schliesse(self):
        if self.w and not self.beschaeftigt:
            self.w.destroy()
            self.w = None

    def auslassen(self, neu):
        self.app.cfg["updates_aus"] = neu["version"]
        self.app.sichere_cfg()
        self.schliesse()

    def hole(self, neu):
        _, ziel, _ = pfade()
        anteil = [0.0]
        self.knoepfe([])
        self.status.config(text="Wird geladen …")
        self.status.pack(anchor="w", pady=(10, 4), before=self.leiste)
        self.balken.pack(fill="x", before=self.leiste)

        def arbeit():
            lade(neu, ziel, lambda a: anteil.__setitem__(0, a))
            probelauf(ziel, neu["version"])

        def fortschritt():
            if self.w and self.beschaeftigt:
                self.balken.config(value=anteil[0])
                if anteil[0] >= 1:
                    self.status.config(text="Wird geprüft …")
                self.w.after(200, fortschritt)

        self.im_hintergrund(arbeit, self.geladen)
        fortschritt()

    def geladen(self, _, fehler):
        if not fehler:
            try:
                tausche()
                self.app.quit()
                return
            except UpdateFehler as e:
                fehler = str(e)
        self.balken.pack_forget()
        self.status.config(text=f"{fehler}\nDie bisherige Version läuft weiter.")
        self.knoepfe([("Von Hand laden", lambda: (webbrowser.open(SEITE), self.schliesse())),
                      ("Schließen", self.schliesse)])


def raeume_auf(app, versuche=10):
    """Löscht nach einem Update die alte Datei, sobald sie frei ist."""
    _, _, alt = pfade()
    if ist_exe() and not loesche(alt) and versuche:
        app.root.after(3000, lambda: raeume_auf(app, versuche - 1))
