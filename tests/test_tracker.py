from fakes import FakeWin32
from kingdomwindows.engine.arranger import Arranger
from kingdomwindows.engine.events import ELEVATION, NOTE, WARNING, EventBus
from kingdomwindows.engine.session import Session
from kingdomwindows.engine.tracker import ClientTracker
from kingdomwindows.model.profile import ClientDef, LaunchSpec, MatchRule
from support import Recorder, make_profile


def setup(profile=None, launcher=None):
    fake, bus = FakeWin32(), EventBus()
    session = Session(profile or make_profile(3))
    arr = Arranger(fake, session, bus)
    tracker = ClientTracker(fake, session, arr, bus, launcher or (lambda spec: 999))
    rec = Recorder(bus, NOTE, WARNING, ELEVATION)
    return fake, session, tracker, rec


def test_matches_by_exe_case_insensitive_and_regex():
    p = make_profile()
    p.match = MatchRule(["ExeFile.exe"], r"^EVE - ")
    fake, session, tracker, _ = setup(p)
    assert tracker.matches(fake.info(fake.add(1, title="EVE - Bob", exe="exefile.exe").hwnd))
    assert not tracker.matches(fake.info(fake.add(2, title="EVE", exe="exefile.exe").hwnd))
    assert not tracker.matches(fake.info(fake.add(3, title="EVE - Bob", exe="wow.exe").hwnd))
    assert tracker.matches(fake.info(fake.add(4, title="Test - Client 2", exe="exefile.exe").hwnd))


def test_poll_adopts_matching_windows_in_order():
    fake, session, tracker, _ = setup()
    fake.add(101)
    fake.add(500, title="Notepad", exe="notepad.exe")
    fake.add(102)
    tracker.poll()
    assert [c.hwnd for c in session.clients] == [101, 102, None]
    assert [c.slot for c in session.clients] == [0, 1, None]


def test_extra_windows_are_unplaced_with_note():
    fake, session, tracker, rec = setup(make_profile(1))
    fake.add(101)
    fake.add(102)
    tracker.poll()
    tracker.poll()
    assert session.client(1).hwnd == 101 and list(session.unplaced) == [102]
    assert rec.names() == [NOTE]


def test_identify_by_character_and_renamed_title():
    p = make_profile(3)
    p.clients[2] = ClientDef("Scout", character="Alice")
    fake, session, tracker, _ = setup(p)
    assert tracker.identify(fake.info(fake.add(1, title="World of Warcraft - Alice").hwnd)).number == 3
    assert tracker.identify(fake.info(fake.add(2, title="Test - Client 2").hwnd)).number == 2


def test_fallback_prefers_clients_without_character():
    p = make_profile(2)
    p.clients[0] = ClientDef("Main", character="Bob")
    fake, session, tracker, _ = setup(p)
    assert tracker.identify(fake.info(fake.add(1, title="World of Warcraft").hwnd)).number == 2


def test_window_closing_and_returning_reuses_slot():
    fake, session, tracker, _ = setup()
    for h in (101, 102, 103):
        fake.add(h)
    tracker.poll()
    fake.close(102)
    tracker.poll()
    c2 = session.client(2)
    assert (c2.hwnd, c2.slot, c2.last_slot) == (None, None, 1)
    assert session.occupant(1) is None
    fake.add(104)
    tracker.poll()
    assert (c2.hwnd, c2.slot) == (104, 1)


def test_main_stays_empty_when_main_client_exits():
    fake, session, tracker, _ = setup()
    for h in (101, 102):
        fake.add(h)
    tracker.poll()
    fake.close(101)
    tracker.poll()
    assert session.main_client() is None and session.client(2).slot == 1


def test_launch_and_identify_by_pid():
    p = make_profile(2)
    p.clients[1] = ClientDef("Healer", launch=LaunchSpec(r"C:\Games\Wow.exe"))
    launched = []
    fake, session, tracker, _ = setup(p, launcher=lambda spec: launched.append(spec) or 4242)
    assert tracker.launchable() == [2]
    assert tracker.launch_client(2) is True
    assert launched[0].exe_path == r"C:\Games\Wow.exe" and session.launched_pids == {4242: 2}
    fake.add(201, pid=4242)
    tracker.poll()
    assert session.client(2).hwnd == 201 and session.pending_launch == []
    assert tracker.launchable() == []
    assert tracker.launch_client(1) is False   # no launch spec


def test_launcher_error_becomes_warning():
    p = make_profile(1)
    p.clients[0] = ClientDef("A", launch=LaunchSpec(r"C:\nope.exe"))

    def boom(spec):
        raise OSError("file not found")

    fake, session, tracker, rec = setup(p, launcher=boom)
    assert tracker.launch_client(1) is False
    assert rec.names() == [WARNING] and "file not found" in rec.events[0][1]["text"]


def test_elevation_warning_once():
    fake, session, tracker, rec = setup()
    fake.add(101, elevated=True)
    fake.add(102, elevated=True)
    tracker.poll()
    assert rec.names() == [ELEVATION]


def test_unplaced_window_is_adopted_when_a_client_frees_up():
    fake, session, tracker, _ = setup(make_profile(1))
    fake.add(101)
    fake.add(102)
    tracker.poll()
    assert session.clients[0].hwnd == 101 and 102 in session.unplaced
    fake.close(101)
    tracker.poll()
    assert session.clients[0].hwnd == 102
    assert session.unplaced == {}

def test_assign_unplaced_window_replaces_clients_window():
    fake, session, tracker, _ = setup(make_profile(1))
    fake.add(101)
    fake.add(102, title="Other WoW")
    tracker.poll()
    assert session.clients[0].hwnd == 101 and 102 in session.unplaced
    assert tracker.assign(1, 102) is None
    cs = session.clients[0]
    assert cs.hwnd == 102 and cs.slot == 0
    assert fake.windows[102].title == "Test - Client 1"
    assert fake.windows[101].title == "World of Warcraft"      # released
    assert fake.windows[101].style == 0x10CF0000
    assert list(session.unplaced) == [101]


def test_assign_window_of_other_client_swaps_identities():
    fake, session, tracker, _ = setup()
    fake.add(101)
    fake.add(102)
    tracker.poll()
    assert tracker.assign(1, 102) is None
    assert session.clients[0].hwnd == 102 and session.clients[1].hwnd == 101


def test_assign_rejects_missing_and_foreign_windows():
    fake, session, tracker, _ = setup()
    fake.add(101)
    fake.add(500, title="Notepad", exe="notepad.exe")
    tracker.poll()
    assert "no client 9" in tracker.assign(9, 101)
    assert "not a visible" in tracker.assign(1, 4242)
    assert "notepad.exe" in tracker.assign(2, 500)
    assert tracker.assign(1, 101) is None            # already that client: nothing to do
