import importlib.util
import tomllib
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

import kingdomwindows

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"


def load_build():
    spec = importlib.util.spec_from_file_location("kw_build", ROOT / "scripts" / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_versions_match():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == kingdomwindows.__version__ == "0.2.0"
    assert any(d.startswith("pyinstaller") for d in pyproject["project"]["optional-dependencies"]["dev"])


def test_manifest_declares_dpi_awareness_and_as_invoker():
    text = (PACKAGING / "app.manifest").read_text(encoding="utf-8")
    root = ET.fromstring(text)                       # well-formed XML
    ns = {"a": "urn:schemas-microsoft-com:asm.v1"}
    assert root.find("a:assemblyIdentity", ns).get("version") == kingdomwindows.__version__ + ".0"
    assert "<dpiAwareness" in text and ">PerMonitorV2<" in text
    assert 'level="asInvoker"' in text


def test_spec_references_existing_files():
    spec = (PACKAGING / "KingdomWindows.spec").read_text(encoding="utf-8")
    for needed in ('"launch.py"', '"app.manifest"', 'name="KingdomWindows"', "console=False",
                   "COLLECT("):
        assert needed in spec
    assert (PACKAGING / "launch.py").exists() and (PACKAGING / "app.manifest").exists()


def test_zip_folder_puts_files_under_one_top_folder(tmp_path):
    build = load_build()
    folder = tmp_path / "KingdomWindows"
    (folder / "sub").mkdir(parents=True)
    (folder / "KingdomWindows.exe").write_bytes(b"MZ")
    (folder / "sub" / "a.dll").write_bytes(b"x")
    zip_path = tmp_path / "out.zip"
    build.zip_folder(folder, zip_path)
    with zipfile.ZipFile(zip_path) as z:
        assert sorted(z.namelist()) == ["KingdomWindows/KingdomWindows.exe", "KingdomWindows/sub/a.dll"]


def test_check_manifest(tmp_path):
    build = load_build()
    good, bad = tmp_path / "good.exe", tmp_path / "bad.exe"
    good.write_bytes(b"MZ...<dpiAwareness>PerMonitorV2</dpiAwareness>...")
    bad.write_bytes(b"MZ...")
    build.check_manifest(good)
    with pytest.raises(SystemExit):
        build.check_manifest(bad)


def test_make_icon_writes_an_ico(qapp, tmp_path):
    build = load_build()
    path = tmp_path / "icons" / "kw.ico"
    build.make_icon(path)
    assert path.read_bytes()[:4] == b"\x00\x00\x01\x00"     # ICO header
