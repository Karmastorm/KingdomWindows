from fakes import FakeWin32
from kingdomwindows.engine.ports import WindowInfo
from kingdomwindows.model.geometry import Rect


def test_fake_basics():
    fake = FakeWin32()
    fake.add(1, rect=Rect(0, 0, 100, 100))
    fake.add(2, pid=77, title="EVE - Bob", exe="exefile.exe", rect=Rect(100, 0, 100, 100))
    assert fake.info(2) == WindowInfo(2, 77, "EVE - Bob", "exefile.exe")
    assert fake.window_at(150, 50) == 2 and fake.window_at(500, 500) == 0
    fake.move_many([(1, Rect(5, 5, 10, 10))])
    assert fake.get_rect(1) == Rect(5, 5, 10, 10)
    fake.focus_refusals = 1
    fake.set_foreground(1)
    assert fake.foreground() == 0
    fake.set_foreground(1)
    assert fake.foreground() == 1
    fake.close(1)
    assert not fake.is_window(1)
