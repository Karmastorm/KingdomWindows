"""JSON persistence under %APPDATA%\\KingdomWindows."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .model.geometry import MonitorInfo
from .model.profile import Profile, default_profiles, profile_from_dict, profile_to_dict
from .model.settings import Settings, settings_from_dict, settings_to_dict


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.profiles_dir = self.root / "profiles"
        self.logs_dir = self.root / "logs"
        self.settings_path = self.root / "settings.json"

    @staticmethod
    def default_root() -> Path:
        return Path(os.environ["APPDATA"]) / "KingdomWindows"

    def ensure(self) -> None:
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def profile_path(self, name: str) -> Path:
        safe = re.sub(r"[^\w\- ]", "_", name).strip() or "profile"
        return self.profiles_dir / f"{safe}.json"

    # ---- writing -------------------------------------------------------
    @staticmethod
    def _write_json(path: Path, data: dict) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(path)

    def save_profile(self, p: Profile) -> None:
        p.validate()
        self._write_json(self.profile_path(p.name), profile_to_dict(p))

    def save_settings(self, s: Settings) -> None:
        self._write_json(self.settings_path, settings_to_dict(s))

    # ---- reading -------------------------------------------------------
    @staticmethod
    def _quarantine(path: Path) -> Path:
        bad = path.with_name(path.name + ".bad")
        n = 1
        while bad.exists():
            bad = path.with_name(f"{path.name}.{n}.bad")
            n += 1
        path.replace(bad)
        return bad

    def load_profiles(self) -> tuple[list[Profile], list[str]]:
        profiles: list[Profile] = []
        warnings: list[str] = []
        for path in sorted(self.profiles_dir.glob("*.json")):
            try:
                profiles.append(profile_from_dict(json.loads(path.read_text(encoding="utf-8"))))
            except (ValueError, OSError) as e:   # JSONDecodeError and UnicodeDecodeError are ValueErrors
                bad = self._quarantine(path)
                warnings.append(f"Profile {path.name} is invalid ({e}); moved to {bad.name}")
        return profiles, warnings

    def load_or_create_profiles(self, monitors: list[MonitorInfo]) -> tuple[list[Profile], list[str]]:
        profiles, warnings = self.load_profiles()
        if not profiles:
            profiles = default_profiles(monitors)
            for p in profiles:
                self.save_profile(p)
        return profiles, warnings

    def load_settings(self) -> tuple[Settings, list[str]]:
        if not self.settings_path.exists():
            return Settings(), []
        try:
            return settings_from_dict(json.loads(self.settings_path.read_text(encoding="utf-8"))), []
        except (ValueError, OSError) as e:
            bad = self._quarantine(self.settings_path)
            return Settings(), [f"settings.json is invalid ({e}); moved to {bad.name}, using defaults"]
