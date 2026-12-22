"""Arbeitsplatz einstellen (Anleitung) und Selbstcheck Bildschirmarbeitsplatz nach ASR A6.
Die Antworten bleiben im Fenster; gespeichert wird nur das PDF, das der Nutzer selbst ablegt."""
import datetime as dt
import json
import os
import zlib
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import ImageFont, ImageTk

import figur
from fenster import mittig
from konfig import APP, VERSION, ressource

ANTWORTEN = ("Ja", "Nein", "Weiß nicht", "Trifft nicht zu")
ART = {"S": "Selbst beheben", "SM": "Selbst beheben", "M": "Bitte melden", "H": "Empfehlung"}
REIHENFOLGE = ("Bitte melden", "Selbst beheben", "Empfehlung")
HINWEIS = "Dieser Selbstcheck unterstützt die Gefährdungsbeurteilung deines Arbeitgebers. Er ersetzt sie nicht."
WIEDERHOLEN = 365        # Tage bis zur Erinnerung an einen neuen Selbstcheck
SPAETER = 30             # Tage bis zur nächsten Erinnerung nach „Nein“
GRAU = "#5b6670"
ARME = {"oa_l": 4, "ua_l": 90, "oa_r": 4, "ua_r": 90}   # Unterarme waagerecht, Ellenbogen etwa 90°


def inhalt():
    with open(ressource("daten", "arbeitsplatz.json"), encoding="utf-8") as f:
        return json.load(f)


def schritte(daten, platz):
    """Schritte für den Arbeitsplatz; Texte, die je Arbeitsplatz verschieden sind, aufgelöst."""
    return [{**s, "text": s["text"][platz] if isinstance(s["text"], dict) else s["text"]}
            for s in daten["schritte"] if platz in s.get("nur", (platz,))]


def figur_zu(schritt):
    u = {"id": schritt["id"], "ansicht": "seite", "basis": schritt["basis"], "betont": schritt["betont"],
         "requisit": "schreibtisch", "phasen": [{"pose": ARME}]}
    return figur.bild(u, figur.pose(u, u["phasen"][0]))


def auswertung(gruppen, antworten):
    """{Kategorie: [(Frage, Antwort)]} für alle Fragen mit „Nein“ oder „Weiß nicht“."""
    erg = {k: [] for k in REIHENFOLGE}
    for g in gruppen:
        for q in g["fragen"]:
            a = antworten.get(q["id"], "")
            if a in ("Nein", "Weiß nicht"):
                erg[ART[q["wenn_nein"]]].append((q, a))
    return erg


def pdf_bloecke(daten, antworten, name="", raum="", datum=None):
    datum = datum or dt.date.today()
    b = [("titel", "Selbstcheck Bildschirmarbeitsplatz"), ("text", f"Datum: {datum:%d.%m.%Y}")]
    if name.strip():
        b.append(("text", f"Name: {name.strip()}"))
    if raum.strip():
        b.append(("text", f"Arbeitsplatz/Raum: {raum.strip()}"))
    b.append(("klein", HINWEIS))
    for art, liste in auswertung(daten["gruppen"], antworten).items():
        b.append(("ueber", f"{art} ({len(liste)})"))
        if not liste:
            b.append(("text", "Keine Punkte."))
        for q, a in liste:
            b.append(("text", f"{q['id']}  {q['text']}" + ("  (weiß nicht)" if a == "Weiß nicht" else "")))
            b.append(("klein", f"Tipp: {q['tipp']}  (ASR A6 {q['asr']})"))
    b.append(("ueber", "Alle Antworten"))
    for g in daten["gruppen"]:
        b.append(("fett", g["titel"]))
        b += [("klein", f"{q['id']}  {q['text']}  –  {antworten.get(q['id']) or 'nicht beantwortet'}")
              for q in g["fragen"]]
    b.append(("klein", f"Grundlage: {daten['quelle']}. Erstellt mit {APP} {VERSION}."))
    return b


# ----- PDF ohne Zusatzpakete: Helvetica mit WinAnsi-Zeichensatz (deckt Umlaute, „“, – ab) -----
A4 = (595, 842)
RAND = 56
STIL = {"titel": (True, 16, 0), "ueber": (True, 12, 12), "fett": (True, 10, 6), "text": (False, 10, 4),
        "klein": (False, 9, 1)}   # fett, Größe, Abstand davor
_schriften = {}


def _breite(text, fett, groesse):
    """Arial hat dieselben Zeichenbreiten wie Helvetica."""
    try:
        if fett not in _schriften:
            _schriften[fett] = ImageFont.truetype("arialbd.ttf" if fett else "arial.ttf", 100)
        return _schriften[fett].getlength(text) * groesse / 100
    except OSError:
        return len(text) * groesse * .56  # shortcut: ohne Arial grob geschätzt, reicht für den Umbruch


def _umbrechen(text, fett, groesse, breite):
    zeilen = []
    for absatz in text.split("\n"):
        zeile = ""
        for wort in absatz.split(" "):
            probe = f"{zeile} {wort}" if zeile else wort
            if zeile and _breite(probe, fett, groesse) > breite:
                zeilen.append(zeile)
                zeile = wort
            else:
                zeile = probe
        zeilen.append(zeile)
    return zeilen


def _pdftext(t):
    t = t.encode("cp1252", "replace").decode("latin-1")
    return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def pdf_schreiben(pfad, bloecke):
    seiten, zeilen, y = [], [], A4[1] - RAND
    for stil, text in bloecke:
        fett, groesse, vor = STIL[stil]
        y -= vor
        for z in _umbrechen(text, fett, groesse, A4[0] - 2 * RAND):
            if y - groesse * 1.35 < RAND:
                seiten.append(zeilen)
                zeilen, y = [], A4[1] - RAND
            y -= groesse * 1.35
            zeilen.append(f"BT /{'F2' if fett else 'F1'} {groesse} Tf {RAND} {y:.1f} Td ({_pdftext(z)}) Tj ET")
    seiten.append(zeilen)
    schrift = "<< /Type /Font /Subtype /Type1 /BaseFont /{} /Encoding /WinAnsiEncoding >>"
    objekte = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", schrift.format("Helvetica").encode(),
               schrift.format("Helvetica-Bold").encode()]
    kinder = []
    for z in seiten:
        daten = zlib.compress("\n".join(z).encode("latin-1"))
        objekte.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(daten) + daten + b"\nendstream")
        objekte.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R "
                       b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>" % (*A4, len(objekte)))
        kinder.append(b"%d 0 R" % len(objekte))
    objekte[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kinder), len(kinder))
    out, lagen = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
    for n, o in enumerate(objekte, 1):
        lagen.append(len(out))
        out += b"%d 0 obj\n" % n + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objekte) + 1)
    out += b"".join(b"%010d 00000 n \n" % x for x in lagen)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objekte) + 1, xref)
    with open(pfad, "wb") as f:
        f.write(out)


# ----- Fenster -----
def _fenster(app, titel):
    w = tk.Toplevel(app.root)
    w.title(f"{APP} – {titel}")
    w.resizable(False, False)
    return w, w.winfo_fpixels("1i") / 96


class Anleitung:
    def __init__(self, app):
        self.liste = schritte(inhalt(), app.arbeitsplatz())
        w, px = _fenster(app, "Arbeitsplatz einstellen")
        self.w, self.groesse = w, int(220 * px)
        f = ttk.Frame(w, padding=20)
        f.pack()
        f.rowconfigure(1, minsize=int(200 * px))
        self.bild = ttk.Label(f)
        self.bild.grid(row=0, column=0, rowspan=3, sticky="n", padx=(0, 18))
        self.titel = ttk.Label(f, font=("Segoe UI", 16, "bold"))
        self.titel.grid(row=0, column=1, sticky="w")
        self.text = ttk.Label(f, wraplength=int(420 * px), justify="left", font=("Segoe UI", 11))
        self.text.grid(row=1, column=1, sticky="nw", pady=(8, 0))
        self.quelle = ttk.Label(f, foreground=GRAU)
        self.quelle.grid(row=2, column=1, sticky="sw")
        k = ttk.Frame(f)
        k.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(16, 0))
        self.zurueck = ttk.Button(k, text="Zurück", command=lambda: self.zeige(self.i - 1))
        self.zurueck.pack(side="left")
        self.weiter = ttk.Button(k, command=self.vor)
        self.weiter.pack(side="right")
        self.zeige(0)
        mittig(w)
        w.lift()
        w.focus_force()

    def zeige(self, i):
        self.i, s = i, self.liste[i]
        self.foto = ImageTk.PhotoImage(figur_zu(s).resize((self.groesse, self.groesse)), master=self.w)
        self.bild.config(image=self.foto)
        self.titel.config(text=f"{i + 1}/{len(self.liste)}  {s['titel']}")
        self.text.config(text=s["text"])
        self.quelle.config(text=f"ASR A6, Nr. {s['asr']}")
        self.zurueck.config(state="normal" if i else "disabled")
        self.weiter.config(text="Weiter" if i + 1 < len(self.liste) else "Fertig")

    def vor(self):
        if self.i + 1 < len(self.liste):
            self.zeige(self.i + 1)
        else:
            self.w.destroy()


class Selbstcheck:
    def __init__(self, app):
        self.app, self.daten = app, inhalt()
        self.gruppen = self.daten["gruppen"]
        w, px = _fenster(app, "Selbstcheck Bildschirmarbeitsplatz")
        self.w, self.umbruch = w, int(520 * px)
        self.antwort = {q["id"]: tk.StringVar(w, "") for g in self.gruppen for q in g["fragen"]}
        f = ttk.Frame(w, padding=20)
        f.pack()
        self.kopf = ttk.Label(f, font=("Segoe UI", 16, "bold"))
        self.kopf.pack(anchor="w")
        self.seite = ttk.Frame(f)
        self.seite.pack(anchor="w", fill="x", pady=(8, 0))
        k = ttk.Frame(f)
        k.pack(fill="x", pady=(16, 0))
        self.zurueck = ttk.Button(k, text="Zurück", command=lambda: self.zeige(self.i - 1))
        self.zurueck.pack(side="left")
        self.weiter = ttk.Button(k, text="Weiter", command=lambda: self.zeige(self.i + 1))
        self.weiter.pack(side="right")
        self.zeige(0)
        w.lift()
        w.focus_force()

    def zeige(self, i):
        self.i = i
        for c in self.seite.winfo_children():
            c.destroy()
        self.zurueck.config(state="normal" if i else "disabled")
        if i == len(self.gruppen):
            self.ergebnis()
        else:
            g = self.gruppen[i]
            self.kopf.config(text=f"{i + 1}/{len(self.gruppen)}  {g['titel']}")
            self.weiter.config(text="Weiter" if i + 1 < len(self.gruppen) else "Zum Ergebnis",
                               command=lambda: self.zeige(self.i + 1))
            if i == 0:
                ttk.Label(self.seite, text="Beantworte die Fragen zu deinem Arbeitsplatz. Die Antworten bleiben auf "
                          "diesem Rechner. Am Ende kannst du das Ergebnis als PDF speichern und weitergeben.",
                          wraplength=self.umbruch, justify="left", foreground=GRAU).grid(row=0, column=0, columnspan=4,
                                                                                        sticky="w")
            for n, q in enumerate(g["fragen"]):
                ttk.Label(self.seite, text=f"{q['id']}  {q['text']}", wraplength=self.umbruch, justify="left").grid(
                    row=2 * n + 1, column=0, columnspan=4, sticky="w", pady=(10, 2))
                for s, a in enumerate(ANTWORTEN):
                    ttk.Radiobutton(self.seite, text=a, value=a, variable=self.antwort[q["id"]]).grid(
                        row=2 * n + 2, column=s, sticky="w", padx=(0, 14))
        mittig(self.w)

    def werte(self):
        return {k: v.get() for k, v in self.antwort.items()}

    def ergebnis(self):
        self.app.cfg["selbstcheck_zuletzt"] = dt.date.today().isoformat()
        self.app.sichere_cfg()
        self.kopf.config(text="Ergebnis")
        self.weiter.config(text="Als PDF speichern", command=self.speichern)
        erg = auswertung(self.gruppen, self.werte())
        t = tk.Text(self.seite, width=70, height=16, wrap="word", font=("Segoe UI", 10), relief="flat")
        t.tag_configure("u", font=("Segoe UI", 11, "bold"), spacing1=8)
        t.tag_configure("g", foreground=GRAU)
        for art, liste in erg.items():
            t.insert("end", f"{art} ({len(liste)})\n", "u")
            t.insert("end", "" if liste else "Keine Punkte.\n")
            for q, a in liste:
                t.insert("end", f"{q['id']}  {q['text']}" + ("  (weiß nicht)" if a == "Weiß nicht" else "") + "\n")
                t.insert("end", f"Tipp: {q['tipp']}\n", "g")
        t.insert("end", "\n" + HINWEIS, "g")
        t.config(state="disabled")
        rb = ttk.Scrollbar(self.seite, command=t.yview)
        t.config(yscrollcommand=rb.set)
        t.grid(row=0, column=0, columnspan=2, sticky="nsew")
        rb.grid(row=0, column=2, sticky="ns")
        self.name, self.raum = tk.StringVar(self.w), tk.StringVar(self.w)
        for n, (text, var) in enumerate((("Name (freiwillig)", self.name), ("Arbeitsplatz/Raum (freiwillig)", self.raum))):
            ttk.Label(self.seite, text=text).grid(row=n + 1, column=0, sticky="w", pady=(8, 0))
            ttk.Entry(self.seite, textvariable=var, width=40).grid(row=n + 1, column=1, sticky="w", pady=(8, 0))

    def speichern(self):
        pfad = filedialog.asksaveasfilename(
            parent=self.w, title="Selbstcheck als PDF speichern", defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")], initialdir=os.path.join(os.path.expanduser("~"), "Documents"),
            initialfile=f"Selbstcheck_Bildschirmarbeitsplatz_{dt.date.today():%Y-%m-%d}.pdf")
        if not pfad:
            return
        try:
            pdf_schreiben(pfad, pdf_bloecke(self.daten, self.werte(), self.name.get(), self.raum.get()))
        except OSError as err:
            messagebox.showerror(APP, f"Das PDF ließ sich nicht speichern:\n{err}", parent=self.w)
            return
        try:
            os.startfile(pfad)
        except (OSError, AttributeError):
            pass


def einmal(app):
    """Zeigt die Anleitung einmal, sobald der Arbeitsplatz bekannt ist."""
    if app.cfg["arbeitsplatz"] and not app.cfg["anleitung_gezeigt"]:
        app.cfg["anleitung_gezeigt"] = True
        app.sichere_cfg()
        Anleitung(app)


def faellig(cfg, heute):
    """Nach einem Jahr an den Selbstcheck erinnern; nach „Nein“ erst wieder nach 30 Tagen."""
    if not cfg["selbstcheck_zuletzt"]:
        return False
    if (heute - dt.date.fromisoformat(cfg["selbstcheck_zuletzt"])).days < WIEDERHOLEN:
        return False
    zuletzt = cfg["selbstcheck_erinnert"]
    return not zuletzt or (heute - dt.date.fromisoformat(zuletzt)).days >= SPAETER


def erinnern(app, heute):
    if app.popup or app.gang or not faellig(app.cfg, heute):
        return
    app.cfg["selbstcheck_erinnert"] = heute.isoformat()
    app.sichere_cfg()
    if messagebox.askyesno(APP, "Dein letzter Selbstcheck des Bildschirmarbeitsplatzes ist über ein Jahr her.\n\n"
                                "Möchtest du ihn jetzt wiederholen?"):
        Selbstcheck(app)
