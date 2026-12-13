# Bauen: python -m PyInstaller bewegungspause.spec
import os
import sys

sys.path.insert(0, SPECPATH)
from bewegungspause import make_icon

os.makedirs(workpath, exist_ok=True)
symbol = os.path.join(workpath, "symbol.ico")
make_icon().save(symbol, sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])

a = Analysis(
    ["bewegungspause.py"],
    datas=[("daten", "daten"), ("anleitung", "anleitung"), ("QUELLEN.md", "."), ("LIZENZEN.md", "."), ("LICENSE", "."), ("lizenzen", "lizenzen"), ("sprache", "sprache")],
    hiddenimports=["pystray._win32", "PIL._tkinter_finder"],
    excludes=["numpy", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="Bewegungspause", console=False, upx=False, icon=symbol)
