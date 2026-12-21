from kingdomwindows.engine.events import PROFILES_CHANGED
from kingdomwindows.model import presets
from kingdomwindows.model.geometry import Rect
from kingdomwindows.model.hotkey import MOD_CONTROL
from support import M1, Recorder, build_service


def started(tmp_path, **kw):
    s = build_service(tmp_path, **kw)
    s.fake.add(101)
    s.rec = Recorder(s.bus, PROFILES_CHANGED)
    warnings, failures = s.service.start()
    assert warnings == []
    assert bool(failures) == bool(kw.get("deny"))
    return s


def test_start_activates_first_profile_and_remembers_it(tmp_path):
    s = started(tmp_path)
    assert s.service.active_name == "World of Warcraft"
    assert s.store.load_settings()[0].last_profile == "World of Warcraft"
    assert s.rec.events[-1] == (PROFILES_CHANGED, {
        "names": ["World of Warcraft", "EverQuest", "EVE Online"], "active": "World of Warcraft"})
    assert s.runtime.session.clients[0].hwnd == 101


def test_switch_is_case_insensitive_and_falls_back_to_first(tmp_path):
    s = started(tmp_path)
    s.service.switch("everquest")
    assert s.service.active_name == "EverQuest"
    s.service.switch("no such profile")
    assert s.service.active_name == "World of Warcraft"


def test_save_inactive_profile_does_not_touch_runtime(tmp_path):
    s = started(tmp_path)
    session = s.runtime.session
    draft = s.service.get("EverQuest")
    draft.clients[0].name = "Tank"
    assert s.service.save(draft, "EverQuest") == []
    assert s.runtime.session is session
    assert s.library.get("EverQuest").clients[0].name == "Tank"


def test_save_active_layout_only_updates_in_place(tmp_path):
    s = started(tmp_path)
    session = s.runtime.session
    draft = s.service.get("World of Warcraft")
    draft.layout = presets.grid(M1, 2, 1)
    assert s.service.save(draft, "World of Warcraft") == []
    assert s.runtime.session is session
    assert s.fake.windows[101].rect == Rect(0, 0, 1280, 1440)
    assert s.library.get("World of Warcraft").layout == draft.layout


def test_save_active_other_change_reloads_profile(tmp_path):
    s = started(tmp_path)
    session = s.runtime.session
    draft = s.service.get("World of Warcraft")
    draft.clients[0].name = "Tank"
    s.service.save(draft, "World of Warcraft")
    assert s.runtime.session is not session
    assert s.fake.windows[101].title == "World of Warcraft - Tank"


def test_renaming_active_profile_keeps_it_active(tmp_path):
    s = started(tmp_path)
    draft = s.service.get("World of Warcraft")
    draft.name = "WoW 5-box"
    s.service.save(draft, "World of Warcraft")
    assert s.service.active_name == "WoW 5-box"
    assert s.settings.last_profile == "WoW 5-box"
    assert s.fake.windows[101].title == "WoW 5-box - Client 1"


def test_apply_makes_profile_active(tmp_path):
    s = started(tmp_path)
    draft = s.service.get("EverQuest")
    s.service.apply(draft, "EverQuest")
    assert s.service.active_name == "EverQuest"


def test_create_duplicate_delete(tmp_path):
    s = started(tmp_path)
    assert s.service.create() == "New profile"
    assert s.service.duplicate("EverQuest") == "EverQuest copy"
    assert s.rec.events[-1][1]["names"][-1] == "EverQuest copy"
    s.service.delete("EverQuest")                      # inactive: active profile unchanged
    assert s.service.active_name == "World of Warcraft"
    s.service.delete("World of Warcraft")              # active: switch to the first remaining
    assert s.service.active_name == s.service.names()[0] == "EVE Online"


def test_runtime_passthroughs(tmp_path):
    s = started(tmp_path, deny={(MOD_CONTROL, 0x71)})
    assert [st.running for st in s.service.client_status()][:2] == [True, False]
    assert s.service.unplaced_windows() == []
    assert s.service.hotkey_failures() == {"client:2": "already used by another program"}
    assert s.service.assign(1, 101) is None
    s.service.suspend_hotkeys()
    assert s.reg.registered == {}
    s.service.resume_hotkeys()
    assert len(s.reg.registered) == 7                  # 5 clients + 3 actions - 1 denied


def test_switch_failure_still_emits_profiles_changed_and_propagates(tmp_path, monkeypatch):
    s = started(tmp_path)
    s.rec.events.clear()

    def boom(profile):
        s.runtime.profile = None
        raise RuntimeError("boom")

    monkeypatch.setattr(s.runtime, "load", boom)
    try:
        s.service.switch("EverQuest")
        raised = False
    except RuntimeError:
        raised = True
    assert raised
    assert s.rec.events[-1][1]["active"] == ""
    assert s.settings.last_profile == "World of Warcraft"


def test_delete_active_profile_by_differently_cased_name(tmp_path):
    s = started(tmp_path)
    s.service.delete("world of warcraft")
    assert s.service.active_name == "EverQuest"
