"""Small user-level settings store for Gõ Việt."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


APP_ID = "goviet"
DEFAULTS: dict[str, Any] = {
    "enabled": True,
    "input_method": "telex",
    "suggestions_enabled": True,
    "ai_learning_enabled": False,
}


def config_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / APP_ID / "settings.json"


def load_settings() -> dict[str, Any]:
    path = config_path()
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        stored = {}
    result = DEFAULTS.copy()
    if isinstance(stored, dict):
        result.update({key: value for key, value in stored.items() if key in DEFAULTS})
    return result


def save_settings(settings: dict[str, Any]) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    current = load_settings()
    current.update({key: value for key, value in settings.items() if key in DEFAULTS})
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(path)
