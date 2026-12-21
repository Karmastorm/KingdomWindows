"""Build the release zip: dist/KingdomWindows-<version>.zip (PyInstaller one-folder build).

Run from the repository root:  .venv\\Scripts\\python scripts/build.py
"""
from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from kingdomwindows import __version__  # noqa: E402

ICON = ROOT / "build" / "kingdomwindows.ico"
SPEC = ROOT / "packaging" / "KingdomWindows.spec"
DIST = ROOT / "dist"


def make_icon(path: Path) -> None:
    """Write the tray icon as a Windows .ico (PyInstaller embeds it in the exe)."""
    from PySide6.QtGui import QGuiApplication

    from kingdomwindows.ui.tray import make_icon as tray_icon
    _app = QGuiApplication.instance() or QGuiApplication([])
    path.parent.mkdir(parents=True, exist_ok=True)
    if not tray_icon().pixmap(64, 64).save(str(path), "ICO"):
        raise SystemExit(f"could not write {path}")


def run_pyinstaller() -> Path:
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(DIST), "--workpath", str(ROOT / "build" / "pyinstaller"),
                    str(SPEC)], check=True, cwd=ROOT)
    return DIST / "KingdomWindows"


def check_manifest(exe: Path) -> None:
    if b"PerMonitorV2" not in exe.read_bytes():
        raise SystemExit(f"{exe} has no PerMonitorV2 manifest")


def zip_folder(folder: Path, zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                z.write(f, (Path("KingdomWindows") / f.relative_to(folder)).as_posix())


def main() -> int:
    make_icon(ICON)
    folder = run_pyinstaller()
    check_manifest(folder / "KingdomWindows.exe")
    zip_path = DIST / f"KingdomWindows-{__version__}.zip"
    zip_folder(folder, zip_path)
    print(f"built {zip_path} ({zip_path.stat().st_size // 1_000_000} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
