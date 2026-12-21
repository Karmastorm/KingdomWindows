from fakes import FakeWin32
from kingdomwindows.model.geometry import Rect
from kingdomwindows.ui.window_picker import WindowPicker


def make(**kw):
    fake = FakeWin32()
    fake.add(101, rect=Rect(0, 0, 500, 500))
    fake.add(202, rect=Rect(600, 0, 500, 500))
    return fake, WindowPicker(fake, **kw)


def click(qtbot, fake, x, y):
    fake.cursor = (x, y)
    fake.buttons = True
    qtbot.wait(100)
    fake.buttons = False


def test_picks_window_under_click(qtbot):
    fake, picker = make()
    picker.start()
    assert picker.active
    with qtbot.waitSignal(picker.picked, timeout=2000) as blocker:
        click(qtbot, fake, 700, 100)
    assert blocker.args == [202] and not picker.active


def test_waits_for_the_assign_click_to_be_released_first(qtbot):
    fake, picker = make()
    fake.cursor, fake.buttons = (100, 100), True       # still holding the click on "Assign"
    picker.start()
    qtbot.wait(100)
    fake.buttons = False
    qtbot.wait(100)
    assert picker.active                                # releasing that click picks nothing
    with qtbot.waitSignal(picker.picked, timeout=2000) as blocker:
        click(qtbot, fake, 700, 100)
    assert blocker.args == [202]


def test_ignored_windows_are_not_picked(qtbot):
    fake, picker = make(ignore=lambda hwnd: hwnd == 101)
    picker.start()
    click(qtbot, fake, 100, 100)
    qtbot.wait(100)
    assert picker.active
    with qtbot.waitSignal(picker.picked, timeout=2000) as blocker:
        click(qtbot, fake, 700, 100)
    assert blocker.args == [202]


def test_cancel_and_timeout(qtbot):
    fake, picker = make()
    picker.start()
    with qtbot.waitSignal(picker.cancelled, timeout=1000):
        picker.cancel()
    assert not picker.active
    fast = WindowPicker(fake, timeout_ms=100)
    with qtbot.waitSignal(fast.cancelled, timeout=2000):
        fast.start()
