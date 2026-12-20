"""Click-through, always-on-top overlays (one per monitor): slot borders, labels, messages."""
from __future__ import annotations

import logging
from collections import defaultdict

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..engine.events import (CLIENT_ADDED, CLIENT_REMOVED, FOCUS_CHANGED, HOVER_STATE,
                             LAYOUT_APPLIED, NOTE, PROFILE_LOADED, WARNING, EventBus)
from ..engine.ports import WinAPI
from ..model.geometry import MonitorInfo, Rect
from ..model.profile import OverlayStyle
from ..runtime import Runtime, SlotView

FLASH_MS = 2500

log = logging.getLogger(__name__)


def to_local(rect: Rect, monitor: MonitorInfo, dpr: float) -> tuple[float, float, float, float]:
    """Screen physical rect -> overlay-local logical coords for the overlay covering `monitor`."""
    return ((rect.x - monitor.rect.x) / dpr, (rect.y - monitor.rect.y) / dpr, rect.w / dpr, rect.h / dpr)


def assign_views(views: list[SlotView], monitors: list[MonitorInfo]) -> dict[str, list[SlotView]]:
    out: dict[str, list[SlotView]] = defaultdict(list)
    for v in views:
        cx, cy = v.rect.center
        mon = next((m for m in monitors if m.rect.contains(cx, cy)), None)
        if mon is not None:
            out[mon.device].append(v)
    return dict(out)


def match_screens(origins: list[tuple[int, int]], monitors: list[MonitorInfo]) -> list[str | None]:
    """For each screen origin, the device of the monitor whose rect origin equals it (else None).

    QScreen.name() is a friendly name on Qt 6/Windows, so screens are matched to Win32 monitors
    by their top-left corner in virtual-screen coordinates instead.
    """
    by_origin = {(m.rect.x, m.rect.y): m.device for m in monitors}
    return [by_origin.get(o) for o in origins]


def _qcolor(argb: str) -> QColor:
    return QColor.fromString(argb) if hasattr(QColor, "fromString") else QColor(argb)


class MonitorOverlay(QWidget):
    def __init__(self, screen):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                 | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.qscreen = screen
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.items: list[tuple[tuple[float, float, float, float], SlotView]] = []
        self.style_: OverlayStyle = OverlayStyle()
        self.badge = ""
        self.message = ""
        self.message_is_warning = False

    def set_state(self, items, style: OverlayStyle, badge: str, message: str, warning: bool) -> None:
        self.items, self.style_, self.badge = items, style, badge
        self.message, self.message_is_warning = message, warning
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        st = self.style_
        font = QFont()
        font.setPointSize(10)
        font.setBold(True)
        p.setFont(font)
        for (x, y, w, h), v in self.items:
            width = st.active_border_px if v.active else st.border_px
            color = _qcolor(st.active_color if v.active else st.dim_color)
            p.setPen(QPen(color, width))
            p.setBrush(Qt.BrushStyle.NoBrush)
            half = width / 2
            p.drawRect(QRectF(x + half, y + half, w - width, h - width))
            if st.show_labels:
                label = f"{v.number} · {v.name}"
                box = QRectF(x + width + 4, y + width + 4, p.fontMetrics().horizontalAdvance(label) + 12, 22)
                p.fillRect(box, QColor(0, 0, 0, 150))
                p.setPen(color)
                p.drawText(box, Qt.AlignmentFlag.AlignCenter, label)
        for i, (text, warn) in enumerate([(self.badge, False), (self.message, self.message_is_warning)]):
            if not text:
                continue
            tw = p.fontMetrics().horizontalAdvance(text) + 24
            box = QRectF((self.width() - tw) / 2, 12 + i * 32, tw, 26)
            p.fillRect(box, QColor(160, 30, 30, 200) if warn else QColor(0, 0, 0, 180))
            p.setPen(QColor("white"))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
        p.end()


class OverlayManager:
    def __init__(self, runtime: Runtime, bus: EventBus, api: WinAPI):
        self.runtime = runtime
        self.api = api
        self.overlays: dict[str, MonitorOverlay] = {}   # keyed by Win32 monitor device
        self._message = ""
        self._warning = False
        self._clear_timer = QTimer()
        self._clear_timer.setSingleShot(True)
        self._clear_timer.timeout.connect(self._clear_message)
        for name in (FOCUS_CHANGED, LAYOUT_APPLIED, CLIENT_ADDED, CLIENT_REMOVED, HOVER_STATE, PROFILE_LOADED):
            bus.subscribe(name, lambda **_: self.refresh())
        bus.subscribe(NOTE, lambda text: self.flash(text))
        bus.subscribe(WARNING, lambda text: self.flash(text, warning=True))
        app = QGuiApplication.instance()
        app.screenAdded.connect(lambda _s: self.rebuild())
        app.screenRemoved.connect(lambda _s: self.rebuild())
        self.rebuild()

    def rebuild(self) -> None:
        self.close_all()
        screens = QGuiApplication.screens()
        origins = [(s.geometry().topLeft().x(), s.geometry().topLeft().y()) for s in screens]
        devices = match_screens(origins, self.api.monitors())
        for screen, device in zip(screens, devices):
            if device is None:
                log.warning("No Win32 monitor matches screen %r at %s; no overlay created",
                            screen.name(), screen.geometry().topLeft())
                continue
            ov = MonitorOverlay(screen)
            self.overlays[device] = ov
            ov.show()
        self.refresh()

    def close_all(self) -> None:
        for ov in self.overlays.values():
            ov.close()
            ov.deleteLater()
        self.overlays.clear()

    def flash(self, text: str, warning: bool = False) -> None:
        self._message, self._warning = text, warning
        self._clear_timer.start(FLASH_MS)
        self.refresh()

    def _clear_message(self) -> None:
        self._message = ""
        self.refresh()

    def refresh(self) -> None:
        profile = self.runtime.profile
        style = profile.options.overlay if profile else OverlayStyle()
        logic = self.runtime.hover_logic
        badge = "Hover paused" if logic is not None and logic.paused else ""
        monitors = {m.device: m for m in self.api.monitors()}
        per_device = assign_views(self.runtime.slot_views(), list(monitors.values())) if style.enabled else {}
        primary = next((m.device for m in monitors.values() if m.primary), None)
        for device, ov in self.overlays.items():
            mon = monitors.get(device)
            dpr = ov.qscreen.devicePixelRatio()
            items = [(to_local(v.rect, mon, dpr), v) for v in per_device.get(device, [])] if mon else []
            is_primary = device == primary
            ov.set_state(items, style, badge if is_primary else "",
                         self._message if is_primary else "", self._warning)
