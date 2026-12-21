import json

from kingdomwindows.model.settings import Settings
from kingdomwindows.storage import Store
from support import M1, make_profile


def test_profile_path_sanitizes_name(tmp_path):
    store = Store(tmp_path)
    assert store.profile_path("WoW: 5/box").name == "WoW_ 5_box.json"


def test_save_and_load_profiles(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    p = make_profile()
    store.save_profile(p)
    profiles, warnings = store.load_profiles()
    assert profiles == [p] and warnings == []


def test_bad_profile_is_quarantined(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    store.save_profile(make_profile())
    bad = store.profiles_dir / "Broken.json"
    bad.write_text("{ not json", encoding="utf-8")
    profiles, warnings = store.load_profiles()
    assert [p.name for p in profiles] == ["Test"]
    assert len(warnings) == 1 and "Broken.json" in warnings[0]
    assert not bad.exists()
    assert (store.profiles_dir / "Broken.json.bad").exists()


def test_quarantine_does_not_overwrite_existing_bad_file(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    (store.profiles_dir / "X.json.bad").write_text("old", encoding="utf-8")
    (store.profiles_dir / "X.json").write_text("{", encoding="utf-8")
    store.load_profiles()
    assert (store.profiles_dir / "X.json.bad").read_text(encoding="utf-8") == "old"
    assert (store.profiles_dir / "X.json.1.bad").exists()


def test_first_run_creates_default_profiles(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    profiles, warnings = store.load_or_create_profiles([M1])
    assert [p.name for p in profiles] == ["World of Warcraft", "EverQuest", "EVE Online"]
    assert sorted(f.name for f in store.profiles_dir.glob("*.json")) == [
        "EVE Online.json", "EverQuest.json", "World of Warcraft.json"]
    assert warnings == []


def test_settings_missing_bad_and_saved(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    assert store.load_settings() == (Settings(), [])
    (tmp_path / "settings.json").write_text(json.dumps({"schema_version": 1, "wat": 1}), encoding="utf-8")
    settings, warnings = store.load_settings()
    assert settings == Settings() and len(warnings) == 1
    assert (tmp_path / "settings.json.bad").exists()
    store.save_settings(Settings(last_profile="EverQuest"))
    assert store.load_settings() == (Settings(last_profile="EverQuest"), [])


def test_bom_saved_files_load(tmp_path):
    """F1: Notepad-style UTF-8 BOM must not quarantine hand edits."""
    store = Store(tmp_path)
    store.ensure()
    p = make_profile()
    store.save_profile(p)
    path = store.profile_path(p.name)
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    store.settings_path.write_bytes(b"\xef\xbb\xbf" + json.dumps(
        {"schema_version": 1, "last_profile": "Test", "log_level": "INFO"}).encode())
    profiles, warnings = store.load_profiles()
    assert profiles == [p] and warnings == []
    assert store.load_settings() == (Settings(last_profile="Test"), [])


def test_failed_quarantine_rename_warns_and_continues(tmp_path, monkeypatch):
    """F3: a locked file must not crash startup."""
    store = Store(tmp_path)
    store.ensure()
    store.save_profile(make_profile())
    (store.profiles_dir / "Broken.json").write_text("{ nope", encoding="utf-8")
    store.settings_path.write_text("{ nope", encoding="utf-8")

    def locked(self, target):
        raise PermissionError("locked")
    monkeypatch.setattr(type(tmp_path), "replace", locked)
    profiles, warnings = store.load_profiles()
    assert [p.name for p in profiles] == ["Test"]
    assert len(warnings) == 1 and "Broken.json" in warnings[0]
    settings, swarnings = store.load_settings()
    assert settings == Settings() and len(swarnings) == 1
