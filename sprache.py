"""Gesprochene Anweisungen zu den Übungen. Eigene Aufnahmen (WAV) gehen vor, sonst spricht die deutsche Windows-Stimme.

python sprache.py   listet alle Sätze mit dem Dateinamen, unter dem eine Aufnahme abgelegt werden kann.
"""
import ctypes
import os
import re
from xml.sax.saxutils import escape

from konfig import DATEN_DIR, IS_WIN, ressource

ORDNER = "sprache"
KURZ = 1.2          # kürzere Schritte werden nur beim ersten Mal angesagt, wenn sie einen Block beginnen
WIEDER = 2.5        # ab dieser Länge wird ein Schritt bei jeder Wiederholung angesagt
RESTZEIT = 5        # „Noch 5 Sekunden“ bei Haltezeiten ab LANG
LANG = 10
NOCH = f"Noch {RESTZEIT} Sekunden"
FERTIG = "Geschafft"
TEMPO = 2           # Windows-Stimme etwas schneller als normal (-10 bis 10)

CLSID_SPVOICE = "{96749377-3391-11D2-9EE3-00C04F797396}"
IID_ISPVOICE = "{6C44DF74-72B9-4992-A1EC-EF996E0422D4}"
SPEAK, SPF_ASYNC, SPF_PURGE, SPF_XML = 20, 1, 2, 8   # Platz von Speak in der Methodentabelle von ISpVoice


def dateiname(text):
    t = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") + ".wav"


def sprechtext(name):
    """Übungsname ohne Zusätze in Klammern, z. B. „(20-20-20)“."""
    return re.sub(r"\s*\(.*?\)", "", name).strip()


def aufnahme(text):
    n = dateiname(text)
    for p in (os.path.join(DATEN_DIR, ORDNER, n), ressource(ORDNER, n)):
        if os.path.isfile(p):
            return p
    return None


def deutsche_stimme():
    """Ist eine deutsche Windows-Stimme installiert?"""
    if not IS_WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Speech\Voices\Tokens") as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    with winreg.OpenKey(k, winreg.EnumKey(k, i) + r"\Attributes") as a:
                        if "407" in str(winreg.QueryValueEx(a, "Language")[0]).lower().split(";"):
                            return True
                except OSError:
                    pass
    except OSError:
        pass
    return False


def ansage(alt, neu, gesagt):
    """Was zu Beginn eines Schritts gesagt wird, oder None. gesagt: Texte, die in dieser Übung schon kamen."""
    text, dauer = neu["text"], neu["weg"] + neu["halten"]
    if text not in gesagt:
        if dauer >= KURZ or neu.get("start"):
            gesagt.add(text)
            return text
        return None
    if neu["gesamt"] > 1 and neu["zahl"] != (alt["zahl"] if alt else 0):
        return str(neu["zahl"])     # bei Wiederholungen mitzählen
    return text if dauer >= WIEDER else None


def saetze(uebungen):
    """Alle Sätze, die bei diesen Übungen vorkommen können."""
    import figur
    s = []
    for u in uebungen:
        s.append(sprechtext(u["name"]))
        plan = figur.zeitplan(u) or []
        gesagt, alt = set(), None
        for neu in plan:
            s.append(ansage(alt, neu, gesagt))
            alt = neu
        if any(x["halten"] >= LANG for x in plan):
            s.append(NOCH)
    s.append(FERTIG)
    return list(dict.fromkeys(x for x in s if x))


class Stimme:
    def __init__(self):
        self.sapi = None    # None = noch nicht versucht, False = nicht verfügbar

    def _voice(self):
        if self.sapi is None:
            self.sapi = False
            if IS_WIN and deutsche_stimme():
                try:
                    ole = ctypes.OleDLL("ole32")
                    try:
                        ole.CoInitialize(None)
                    except OSError:
                        pass  # schon anders eingerichtet
                    clsid, iid = (ctypes.c_byte * 16)(), (ctypes.c_byte * 16)()
                    ole.CLSIDFromString(CLSID_SPVOICE, clsid)
                    ole.CLSIDFromString(IID_ISPVOICE, iid)
                    p = ctypes.c_void_p()
                    ole.CoCreateInstance(clsid, None, 0x17, iid, ctypes.byref(p))
                    self.sapi = p
                except OSError:
                    pass
        return self.sapi

    def _speak(self, xml, flags):
        v = self._voice()
        if not v:
            return False
        tabelle = ctypes.cast(v, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        speak = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_ulong,
                                   ctypes.c_void_p)(tabelle[SPEAK])
        try:
            speak(v, xml, flags, None)
            return True
        except OSError:
            return False

    def sprich(self, text, warten=False):
        """Sagt text und bricht dabei ab, was gerade gesprochen wird. False, wenn nichts zu hören ist."""
        if not IS_WIN or not text:
            return False
        import winsound
        datei = aufnahme(text)
        if datei:
            self._speak("", SPF_PURGE | (0 if warten else SPF_ASYNC)) if self.sapi else None
            try:
                winsound.PlaySound(datei, winsound.SND_FILENAME | winsound.SND_NODEFAULT |
                                   (0 if warten else winsound.SND_ASYNC))
                return True
            except RuntimeError:
                return False
        winsound.PlaySound(None, 0)
        xml = f'<voice required="Language=407"><rate absspeed="{TEMPO}">{escape(text)}</rate></voice>'
        return self._speak(xml, SPF_XML | SPF_PURGE | (0 if warten else SPF_ASYNC))

    def stopp(self):
        if IS_WIN:
            import winsound
            winsound.PlaySound(None, 0)
            if self.sapi:
                self._speak("", SPF_ASYNC | SPF_PURGE)


stimme = Stimme()


if __name__ == "__main__":
    import uebungen
    for satz in saetze(uebungen.laden()[0].values()):
        print(f"{dateiname(satz):55} {satz}")
