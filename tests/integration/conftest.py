import pytest

from kingdomwindows.win32.dpi import set_dpi_awareness

set_dpi_awareness()


@pytest.fixture(scope="session")
def _tk_root():
    # One Tk interpreter per process: creating/destroying several is flaky (tcl_findLibrary).
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture
def tk_window(_tk_root):
    import tkinter as tk
    top = tk.Toplevel(_tk_root)
    top.title("KW-IntegrationTest")
    top.geometry("400x300+100+100")
    top.attributes("-topmost", True)
    top.update()
    hwnd = int(top.wm_frame(), 16)
    yield top, hwnd
    top.destroy()
    _tk_root.update()
