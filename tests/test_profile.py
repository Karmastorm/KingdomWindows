import json

import pytest

from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.layout import Layout, Slot
from kingdomwindows.model.profile import (SCHEMA_VERSION, ClientDef, LaunchSpec, default_profiles,
                                          profile_from_dict, profile_to_dict)
from kingdomwindows.model.settings import Settings, settings_from_dict, settings_to_dict
from support import M1, M2, make_profile


def test_defaults():
    p = make_profile()
    assert p.hotkeys.clients[0] == "Ctrl+F1" and p.hotkeys.clients[11] == "Ctrl+F12"
    assert (p.hotkeys.cycle_next, p.hotkeys.cycle_prev) == ("Ctrl+Alt+Right", "Ctrl+Alt+Left")
    assert p.hotkeys.toggle_hover == "Ctrl+Alt+H" and p.hotkeys.reapply_layout == ""
    assert p.options.hover_delay_ms == 150 and p.options.borderless
    assert p.options.hover_only_when_game_foreground and p.options.launch_delay_s == 3.0
    p.validate()


def test_round_trip_through_json():
    p = make_profile()
    p.clients[0] = ClientDef("Tank", character="Bob", launch=LaunchSpec(r"C:\Games\Wow.exe", "-console"))
    d = json.loads(json.dumps(profile_to_dict(p)))
    assert d["schema_version"] == SCHEMA_VERSION
    assert d["layout"]["slots"][0]["rect"] == {"x": 0, "y": 0, "w": 2560, "h": 1080}
    assert profile_from_dict(d) == p


def test_default_profiles_round_trip_and_validate():
    for monitors in ([M1], [M1, M2]):
        profiles = default_profiles(monitors)
        assert [p.name for p in profiles] == ["World of Warcraft", "EverQuest", "EVE Online"]
        for p in profiles:
            p.validate()
            assert profile_from_dict(profile_to_dict(p)) == p
    eve_two = default_profiles([M1, M2])[2]
    assert eve_two.match.title_regex == r"^EVE - "
    assert {s.monitor_id for s in eve_two.layout.slots} == {M1.id, M2.id}


def _dict(**changes):
    d = profile_to_dict(make_profile())
    for path, value in changes.items():
        target = d
        keys = path.split(".")
        for k in keys[:-1]:
            target = target[k]
        target[keys[-1]] = value
    return d


@pytest.mark.parametrize("changes, message", [
    ({"schema_version": 99}, "schema_version"),
    ({"name": "  "}, "name"),
    ({"match.process_names": []}, "process_names"),
    ({"match.title_regex": "(unclosed"}, "title_regex"),
    ({"clients": []}, "at least one client"),
    ({"hotkeys.cycle_next": "Ctrl+Nope"}, "unknown key"),
    ({"options.hover_delay_ms": -1}, "hover_delay_ms"),
    ({"options.bogus": True}, "malformed"),
])
def test_invalid_profiles_raise_value_error(changes, message):
    with pytest.raises(ValueError, match=message):
        profile_from_dict(_dict(**changes))


def test_layout_without_main_is_rejected():
    d = _dict()
    for s in d["layout"]["slots"]:
        s["is_main"] = False
    with pytest.raises(ValueError, match="exactly one main"):
        profile_from_dict(d)


def test_settings_round_trip():
    s = Settings(last_profile="EVE Online", log_level="DEBUG")
    assert settings_from_dict(json.loads(json.dumps(settings_to_dict(s)))) == s
    with pytest.raises(ValueError):
        settings_from_dict({"schema_version": 1, "nope": 1})


def test_non_object_top_level_raises_value_error():
    with pytest.raises(ValueError):
        profile_from_dict([])
    with pytest.raises(ValueError):
        settings_from_dict([])


def test_wrong_typed_options_raise_value_error():
    d = _dict()
    d["options"] = []
    with pytest.raises(ValueError, match="malformed"):
        profile_from_dict(d)
    with pytest.raises(ValueError, match="malformed"):
        profile_from_dict(_dict(**{"options.hover_delay_ms": "x"}))


@pytest.mark.parametrize("bad", [{"log_level": "LOUD"}, {"log_level": 5}, {"last_profile": 3},
                                 {"last_profile": None}])
def test_settings_reject_bad_values(bad):
    with pytest.raises(ValueError):
        settings_from_dict({"schema_version": 1, **bad})


def test_settings_log_level_is_uppercased():
    assert settings_from_dict({"schema_version": 1, "log_level": "debug"}).log_level == "DEBUG"


def test_process_names_string_is_rejected():
    d = profile_to_dict(make_profile())
    d["match"]["process_names"] = "Wow.exe"
    with pytest.raises(ValueError):
        profile_from_dict(d)


def test_hotkey_fields_cover_every_client_and_action():
    from kingdomwindows.model.profile import HotkeyMap, hotkey_fields
    fields = hotkey_fields(HotkeyMap(), client_count=13)
    assert fields[0] == ("client:1", "Client 1", "Ctrl+F1")
    assert fields[12] == ("client:13", "Client 13", "")     # no default beyond F12
    assert [f[0] for f in fields[13:]] == ["cycle_next", "cycle_prev", "toggle_hover", "reapply_layout"]


def test_set_hotkey_grows_client_list_and_sets_actions():
    from kingdomwindows.model.profile import HotkeyMap, set_hotkey
    hk = HotkeyMap()
    set_hotkey(hk, "client:14", "Ctrl+Shift+1")
    assert len(hk.clients) == 14 and hk.clients[12] == "" and hk.clients[13] == "Ctrl+Shift+1"
    set_hotkey(hk, "reapply_layout", "Ctrl+Alt+R")
    assert hk.reapply_layout == "Ctrl+Alt+R"
    with pytest.raises(ValueError):
        set_hotkey(hk, "bogus", "Ctrl+A")


def test_hotkey_conflicts_reports_duplicates_and_invalid_text():
    from kingdomwindows.model.profile import HotkeyMap, hotkey_conflicts
    hk = HotkeyMap(cycle_next="ctrl+f2", toggle_hover="Ctrl+Nope")
    problems = hotkey_conflicts(hk, client_count=3)
    assert problems == {"cycle_next": "same keys as Client 2",
                        "toggle_hover": "unknown key 'Nope' in 'Ctrl+Nope'"}
    assert hotkey_conflicts(HotkeyMap(), client_count=3) == {}
