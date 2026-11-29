# PyInstaller spec for Ihatechess.exe. Rebuild with build.bat (Windows) or: pyinstaller Ihatechess.spec
from pathlib import Path

root = Path(SPECPATH)
icon = root / "assets" / "brand" / "app_icon.ico"
if not icon.exists():
    icon = root / "assets" / "app_icon.ico"

datas = [
    (str(root / "assets"), "assets"),                                   # fonts, icons, pieces, logo
    (str(root / "src" / "chessvision" / "data"), "chessvision/data"),   # opening book
]
if (root / "gallery").is_dir():
    datas.append((str(root / "gallery"), "gallery"))                    # loading-screen pictures

a = Analysis(
    [str(root / "launcher.py")],
    pathex=[str(root / "src")],
    datas=datas,
    excludes=["tkinter", "pytest", "PIL.ImageTk"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="Ihatechess",
    console=False,          # no console window
    icon=str(icon),
    upx=False,              # UPX-packed exes trip antivirus more often
)
