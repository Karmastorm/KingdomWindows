import pytest

from kingdomwindows.win32.dpi import set_dpi_awareness

set_dpi_awareness()


@pytest.fixture
def tk_window():
    import tkinter as tk
    root = tk.Tk()
    root.title("KW-IntegrationTest")
    root.geometry("400x300+100+100")
    root.attributes("-topmost", True)
    root.update()
    hwnd = int(root.wm_frame(), 16)
    yield root, hwnd
    root.destroy()
