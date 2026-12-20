"""ProfileLibrary: the profiles in memory plus their JSON files (create, rename, delete...)."""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Callable

from .model.geometry import MonitorInfo
from .model.profile import Profile, new_profile
from .storage import Store


class ProfileLibrary:
    def __init__(self, store: Store, monitors: Callable[[], list[MonitorInfo]]):
        self.store = store
        self._monitors = monitors
        self._profiles: list[Profile] = []
        self._paths: list[Path] = []   # source file of each profile, parallel to _profiles

    # ---- reading ----------------------------------------------------------
    def load(self) -> list[str]:
        files, warnings = self.store.load_or_create_profile_files(self._monitors())
        self._profiles = []
        self._paths = []
        for path, p in files:
            if self._index(p.name) >= 0:
                warnings.append(f"Profile name {p.name!r} is used by more than one file; "
                                "only the first one was loaded.")
            else:
                self._profiles.append(p)
                self._paths.append(path)
        return warnings

    def names(self) -> list[str]:
        return [p.name for p in self._profiles]

    def _index(self, name: str) -> int:
        key = name.casefold()
        return next((i for i, p in enumerate(self._profiles) if p.name.casefold() == key), -1)

    def has(self, name: str) -> bool:
        return self._index(name) >= 0

    def get(self, name: str) -> Profile:
        i = self._index(name)
        if i < 0:
            raise ValueError(f"There is no profile named {name!r}.")
        return copy.deepcopy(self._profiles[i])

    # ---- naming -----------------------------------------------------------
    def name_problem(self, name: str, ignore: str | None = None) -> str | None:
        """Why `name` can't be used (None if it can). `ignore` is the profile being renamed."""
        if not name.strip():
            return "The profile name is empty."
        if name != name.strip():
            return "The profile name can't start or end with a space."
        file_key = self.store.profile_path(name).name.casefold()
        for p in self._profiles:
            if ignore is not None and p.name == ignore:
                continue
            if p.name.casefold() == name.casefold():
                return f"A profile named {p.name!r} already exists."
            if self.store.profile_path(p.name).name.casefold() == file_key:
                return f"{name!r} would be saved to the same file as {p.name!r}."
        path = self.store.profile_path(name)
        i = self._index(ignore) if ignore is not None else -1
        if path.exists() and (i < 0 or self._paths[i] != path):
            return f"A profile file named {path.name!r} already exists."
        return None

    def unique_name(self, base: str) -> str:
        name, n = base, 2
        while self.name_problem(name) is not None:
            name = f"{base} {n}"
            n += 1
        return name

    # ---- writing ----------------------------------------------------------
    def save(self, profile: Profile, original_name: str | None = None) -> None:
        """Validate and write `profile`. If `original_name` names an existing profile, that one is
        replaced (renamed if the name changed); otherwise `profile` is added."""
        profile.validate()
        i = self._index(original_name if original_name is not None else profile.name)
        problem = self.name_problem(profile.name, ignore=self._profiles[i].name if i >= 0 else None)
        if problem:
            raise ValueError(problem)
        stored = copy.deepcopy(profile)
        self.store.save_profile(stored)
        new_path = self.store.profile_path(stored.name)
        if i < 0:
            self._profiles.append(stored)
            self._paths.append(new_path)
            return
        old_path = self._paths[i]
        if old_path != new_path:
            old_path.unlink(missing_ok=True)
        self._profiles[i] = stored
        self._paths[i] = new_path

    def create(self) -> str:
        p = new_profile(self.unique_name("New profile"), self._monitors())
        self.save(p)
        return p.name

    def duplicate(self, name: str) -> str:
        p = self.get(name)
        p.name = self.unique_name(f"{p.name} copy")
        self.save(p)
        return p.name

    def delete(self, name: str) -> None:
        i = self._index(name)
        if i < 0:
            raise ValueError(f"There is no profile named {name!r}.")
        if len(self._profiles) == 1:
            raise ValueError("The last profile can't be deleted.")
        self._paths[i].unlink(missing_ok=True)
        del self._profiles[i]
        del self._paths[i]
