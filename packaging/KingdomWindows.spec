# PyInstaller spec: one-folder build of KingdomWindows. Run it through scripts/build.py.
# SPECPATH (set by PyInstaller) is the folder containing this file.
import os

ROOT = os.path.dirname(SPECPATH)
HERE = SPECPATH

a = Analysis(
    [os.path.join(HERE, "launch.py")],
    pathex=[ROOT],
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml",
              "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtMultimedia", "PySide6.Qt3DCore"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="KingdomWindows",
    console=False,
    upx=False,
    icon=os.path.join(ROOT, "build", "kingdomwindows.ico"),
    manifest=os.path.join(HERE, "app.manifest"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="KingdomWindows", upx=False)
