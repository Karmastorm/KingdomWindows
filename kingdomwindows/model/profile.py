"""Profile = one game setup: match rule, clients, layout, hotkeys, options."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from . import presets
from .geometry import MonitorInfo, Rect
from .hotkey import parse_hotkey
from .layout import Layout, Slot

SCHEMA_VERSION = 1


@dataclass
class LaunchSpec:
    exe_path: str
    args: str = ""
    working_dir: str = ""


@dataclass
class ClientDef:
    name: str
    character: str = ""
    launch: LaunchSpec | None = None


@dataclass
class MatchRule:
    process_names: list[str]
    title_regex: str | None = None


def _default_client_keys() -> list[str]:
    return [f"Ctrl+F{i}" for i in range(1, 13)]


@dataclass
class HotkeyMap:
    clients: list[str] = field(default_factory=_default_client_keys)
    cycle_next: str = "Ctrl+Alt+Right"
    cycle_prev: str = "Ctrl+Alt+Left"
    toggle_hover: str = "Ctrl+Alt+H"
    reapply_layout: str = ""


_ACTION_FIELDS = (("cycle_next", "Cycle next"), ("cycle_prev", "Cycle previous"),
                  ("toggle_hover", "Toggle hover"), ("reapply_layout", "Re-apply layout"))


def hotkey_fields(hotkeys: HotkeyMap, client_count: int) -> list[tuple[str, str, str]]:
    """(field id, label, hotkey text) for every action that can have a hotkey, in display order."""
    items = [(f"client:{i + 1}", f"Client {i + 1}", hotkeys.clients[i] if i < len(hotkeys.clients) else "")
             for i in range(client_count)]
    items += [(field, label, getattr(hotkeys, field)) for field, label in _ACTION_FIELDS]
    return items


def set_hotkey(hotkeys: HotkeyMap, field: str, text: str) -> None:
    if field.startswith("client:"):
        index = int(field.split(":", 1)[1]) - 1
        if index < 0:
            raise ValueError(f"unknown hotkey field {field!r}")
        while len(hotkeys.clients) <= index:
            hotkeys.clients.append("")
        hotkeys.clients[index] = text
    elif field in dict(_ACTION_FIELDS):
        setattr(hotkeys, field, text)
    else:
        raise ValueError(f"unknown hotkey field {field!r}")


def hotkey_conflicts(hotkeys: HotkeyMap, client_count: int) -> dict[str, str]:
    """Problems to show next to each hotkey before saving: invalid text, or keys used twice."""
    problems: dict[str, str] = {}
    seen: dict = {}
    for field, label, text in hotkey_fields(hotkeys, client_count):
        if not text:
            continue
        try:
            hk = parse_hotkey(text)
        except ValueError as e:
            problems[field] = str(e)
            continue
        if hk in seen:
            problems[field] = f"same keys as {seen[hk]}"
        else:
            seen[hk] = label
    return problems


@dataclass
class OverlayStyle:
    enabled: bool = True
    dim_color: str = "#80FFFFFF"     # #AARRGGBB
    active_color: str = "#FFFFC107"
    border_px: int = 2
    active_border_px: int = 4
    show_labels: bool = True


@dataclass
class ProfileOptions:
    borderless: bool = True
    hover_enabled: bool = True
    hover_delay_ms: int = 150
    hover_only_when_game_foreground: bool = True
    launch_delay_s: float = 3.0
    rename_titles: bool = True
    overlay: OverlayStyle = field(default_factory=OverlayStyle)


@dataclass
class Profile:
    name: str
    match: MatchRule
    clients: list[ClientDef]
    layout: Layout
    hotkeys: HotkeyMap = field(default_factory=HotkeyMap)
    options: ProfileOptions = field(default_factory=ProfileOptions)

    def validate(self) -> None:
        if not self.name.strip():
            raise ValueError("profile name is empty")
        if not self.match.process_names:
            raise ValueError("match.process_names is empty")
        if self.match.title_regex:
            try:
                re.compile(self.match.title_regex)
            except re.error as e:
                raise ValueError(f"bad title_regex: {e}") from e
        if not self.clients:
            raise ValueError("profile needs at least one client")
        self.layout.validate()
        hk = self.hotkeys
        for text in [*hk.clients, hk.cycle_next, hk.cycle_prev, hk.toggle_hover, hk.reapply_layout]:
            if text:
                parse_hotkey(text)
        if self.options.hover_delay_ms < 0:
            raise ValueError("options.hover_delay_ms must be >= 0")
        if self.options.launch_delay_s < 0:
            raise ValueError("options.launch_delay_s must be >= 0")


def profile_to_dict(p: Profile) -> dict:
    d = asdict(p)
    d["schema_version"] = SCHEMA_VERSION
    return d


def _rect(d: dict) -> Rect:
    return Rect(int(d["x"]), int(d["y"]), int(d["w"]), int(d["h"]))


def _obj(value, what: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"malformed profile: {what} must be an object")
    return value


def profile_from_dict(d: dict) -> Profile:
    d = _obj(d, "profile")
    if d.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"unsupported schema_version {d.get('schema_version')!r}")
    try:
        clients = []
        for c in d["clients"]:
            c = _obj(c, "client")
            launch = c.get("launch")
            clients.append(ClientDef(name=str(c["name"]), character=str(c.get("character", "")),
                                     launch=LaunchSpec(**_obj(launch, "launch")) if launch else None))
        slots = []
        for s in _obj(d["layout"], "layout")["slots"]:
            s = _obj(s, "slot")
            slots.append(Slot(str(s["monitor_id"]), _rect(_obj(s["rect"], "rect")),
                              bool(s.get("is_main", False))))
        match = _obj(d["match"], "match")
        if not isinstance(match["process_names"], list):
            raise ValueError("match.process_names must be a list of names")
        opts = dict(_obj(d.get("options", {}), "options"))
        overlay = OverlayStyle(**_obj(opts.pop("overlay", {}), "overlay"))
        p = Profile(
            name=str(d["name"]),
            match=MatchRule(list(match["process_names"]), match.get("title_regex")),
            clients=clients,
            layout=Layout(slots),
            hotkeys=HotkeyMap(**_obj(d.get("hotkeys", {}), "hotkeys")),
            options=ProfileOptions(**opts, overlay=overlay),
        )
        p.validate()  # ValueError from validate() propagates with its own message
    except (KeyError, TypeError, AttributeError) as e:
        raise ValueError(f"malformed profile: {e!r}") from e
    return p


def _clients(n: int) -> list[ClientDef]:
    return [ClientDef(f"Client {i}") for i in range(1, n + 1)]


def new_profile(name: str, monitors: list[MonitorInfo]) -> Profile:
    """Starting point for a profile made in Settings: edit the match rule and clients from here."""
    primary = next((m for m in monitors if m.primary), monitors[0])
    return Profile(name, MatchRule(["game.exe"]), _clients(4),
                   presets.main_plus_strip(primary, "bottom", 3, 0.25))


def default_profiles(monitors: list[MonitorInfo]) -> list[Profile]:
    primary = next((m for m in monitors if m.primary), monitors[0])
    second = next((m for m in monitors if m is not primary), None)
    wow = Profile("World of Warcraft", MatchRule(["Wow.exe"]), _clients(5),
                  presets.main_plus_strip(primary, "bottom", 4, 0.25))
    eq = Profile("EverQuest", MatchRule(["eqgame.exe"]), _clients(6),
                 presets.main_plus_strip(primary, "right", 5, 0.25))
    eve_layout = (presets.main_plus_grid(primary, second, 3, 3) if second
                  else presets.main_plus_strip(primary, "bottom", 8, 0.25))
    eve = Profile("EVE Online", MatchRule(["exefile.exe"], r"^EVE - "), _clients(9), eve_layout)
    return [wow, eq, eve]
