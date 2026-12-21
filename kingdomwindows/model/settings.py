"""Global (non-profile) settings."""
from __future__ import annotations

import logging
from dataclasses import asdict, dataclass

SETTINGS_SCHEMA_VERSION = 1


@dataclass
class Settings:
    last_profile: str = ""
    log_level: str = "INFO"


def settings_to_dict(s: Settings) -> dict:
    d = asdict(s)
    d["schema_version"] = SETTINGS_SCHEMA_VERSION
    return d


def settings_from_dict(d: dict) -> Settings:
    if not isinstance(d, dict):
        raise ValueError("malformed settings: must be an object")
    d = dict(d)
    if d.pop("schema_version", None) != SETTINGS_SCHEMA_VERSION:
        raise ValueError("unsupported settings schema_version")
    try:
        s = Settings(**d)
    except (TypeError, AttributeError) as e:
        raise ValueError(f"malformed settings: {e!r}") from e
    if not isinstance(s.last_profile, str):
        raise ValueError("malformed settings: last_profile must be a string")
    if not isinstance(s.log_level, str) or s.log_level.upper() not in logging.getLevelNamesMapping():
        raise ValueError(f"malformed settings: unknown log_level {s.log_level!r}")
    s.log_level = s.log_level.upper()
    return s
