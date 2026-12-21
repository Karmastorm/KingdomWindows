"""Per-monitor DPI awareness so all coordinates are physical pixels.

In the app, QApplication already sets per-monitor-v2 awareness; call this only in
processes without Qt (integration tests, scripts)."""
import ctypes

DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)


def set_dpi_awareness() -> None:
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
    except AttributeError:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
