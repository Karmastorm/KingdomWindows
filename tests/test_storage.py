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
