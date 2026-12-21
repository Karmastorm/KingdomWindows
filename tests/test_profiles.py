import json

import pytest

from kingdomwindows.profiles import ProfileLibrary
from kingdomwindows.storage import Store
from support import M1


def make_library(tmp_path):
    store = Store(tmp_path)
    store.ensure()
    lib = ProfileLibrary(store, lambda: [M1])
    assert lib.load() == []
    return store, lib


def test_first_run_creates_defaults_then_loads_in_file_order(tmp_path):
    store, lib = make_library(tmp_path)
    assert lib.names() == ["World of Warcraft", "EverQuest", "EVE Online"]
    again = ProfileLibrary(store, lambda: [M1])
    assert again.load() == []
    assert again.names() == ["EVE Online", "EverQuest", "World of Warcraft"]


def test_get_returns_an_independent_copy(tmp_path):
    _, lib = make_library(tmp_path)
    p = lib.get("everquest")                      # case-insensitive lookup
    p.clients.clear()
    assert len(lib.get("EverQuest").clients) == 6
    with pytest.raises(ValueError):
        lib.get("Nope")


def test_create_and_duplicate_pick_unique_names(tmp_path):
    store, lib = make_library(tmp_path)
    assert lib.create() == "New profile"
    assert lib.create() == "New profile 2"
    new = lib.get("New profile")
    assert new.match.process_names == ["game.exe"] and len(new.clients) == 4
    assert lib.duplicate("EverQuest") == "EverQuest copy"
    assert len(lib.get("EverQuest copy").clients) == 6
    assert (tmp_path / "profiles" / "EverQuest copy.json").exists()


def test_save_renames_file_in_place(tmp_path):
    _, lib = make_library(tmp_path)
    p = lib.get("EverQuest")
    p.name = "EQ box"
    lib.save(p, "EverQuest")
    assert lib.names() == ["World of Warcraft", "EQ box", "EVE Online"]
    assert not (tmp_path / "profiles" / "EverQuest.json").exists()
    data = json.loads((tmp_path / "profiles" / "EQ box.json").read_text(encoding="utf-8"))
    assert data["name"] == "EQ box"


def test_name_problems(tmp_path):
    _, lib = make_library(tmp_path)
    p = lib.get("EverQuest")
    p.name = "world of warcraft"
    with pytest.raises(ValueError, match="already exists"):
        lib.save(p, "EverQuest")
    p.name = "A_B"
    lib.save(p)                                   # saved as a new profile
    q = lib.get("EverQuest")
    q.name = "A/B"                                # same file name as "A_B"
    with pytest.raises(ValueError, match="same file"):
        lib.save(q, "EverQuest")
    assert lib.name_problem("  ") == "The profile name is empty."
    assert lib.name_problem(" padded") == "The profile name can't start or end with a space."
    assert lib.name_problem("EverQuest", ignore="EverQuest") is None


def test_save_rejects_invalid_profile(tmp_path):
    _, lib = make_library(tmp_path)
    p = lib.get("EverQuest")
    p.clients = []
    with pytest.raises(ValueError, match="at least one client"):
        lib.save(p, "EverQuest")


def test_delete_removes_file_but_never_the_last_profile(tmp_path):
    _, lib = make_library(tmp_path)
    lib.delete("EverQuest")
    assert not (tmp_path / "profiles" / "EverQuest.json").exists()
    lib.delete("EVE Online")
    with pytest.raises(ValueError, match="last profile"):
        lib.delete("World of Warcraft")


def test_duplicate_names_across_files_keep_the_first(tmp_path):
    store, lib = make_library(tmp_path)
    src = tmp_path / "profiles" / "World of Warcraft.json"
    (tmp_path / "profiles" / "Zz copy.json").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    again = ProfileLibrary(store, lambda: [M1])
    warnings = again.load()
    assert again.names().count("World of Warcraft") == 1
    assert len(warnings) == 1 and "more than one file" in warnings[0]


def test_mismatched_file_is_protected_renamed_and_deleted(tmp_path):
    store, lib = make_library(tmp_path)
    d = tmp_path / "profiles"
    bar = json.loads((d / "EverQuest.json").read_text(encoding="utf-8"))
    bar["name"] = "Bar"
    (d / "Foo.json").write_text(json.dumps(bar), encoding="utf-8")
    (d / "EverQuest.json").unlink()
    lib = ProfileLibrary(store, lambda: [M1])
    assert lib.load() == []
    before = (d / "Foo.json").read_text(encoding="utf-8")
    assert "already exists" in lib.name_problem("Foo")
    p = lib.get("World of Warcraft")
    p.name = "Foo"
    with pytest.raises(ValueError, match="already exists"):
        lib.save(p, "World of Warcraft")
    assert (d / "Foo.json").read_text(encoding="utf-8") == before
    b = lib.get("Bar")
    b.name = "Baz"
    lib.save(b, "Bar")
    assert not (d / "Foo.json").exists() and (d / "Baz.json").exists()
    lib.delete("Baz")
    assert not (d / "Baz.json").exists()
    lib2 = ProfileLibrary(store, lambda: [M1])
    lib2.load()
    assert not lib2.has("Bar") and not lib2.has("Baz")


def test_delete_removes_mismatched_source_file(tmp_path):
    store, lib = make_library(tmp_path)
    d = tmp_path / "profiles"
    bar = json.loads((d / "EverQuest.json").read_text(encoding="utf-8"))
    bar["name"] = "Bar"
    (d / "Foo.json").write_text(json.dumps(bar), encoding="utf-8")
    again = ProfileLibrary(store, lambda: [M1])
    again.load()
    again.delete("Bar")
    assert not (d / "Foo.json").exists()


def test_skipped_duplicate_file_is_not_overwritten(tmp_path):
    store, lib = make_library(tmp_path)
    d = tmp_path / "profiles"
    (d / "Zz copy.json").write_text((d / "World of Warcraft.json").read_text(encoding="utf-8"), encoding="utf-8")
    again = ProfileLibrary(store, lambda: [M1])
    again.load()
    before = (d / "Zz copy.json").read_text(encoding="utf-8")
    p = again.get("EverQuest")
    p.name = "Zz copy"
    with pytest.raises(ValueError, match="already exists"):
        again.save(p, "EverQuest")
    with pytest.raises(ValueError, match="already exists"):
        again.save(p)                              # as a new profile
    assert (d / "Zz copy.json").read_text(encoding="utf-8") == before
