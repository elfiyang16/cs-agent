"""YAML prompt loader."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class PromptConfig(BaseModel):
    """Prompt configuration schema."""

    version: str
    description: str
    system_prompt: str


def load_prompt(name: str) -> PromptConfig:
    """Load and validate a YAML prompt by name."""
    if "/" in name or ".." in name:
        raise ValueError(f"Invalid prompt name: {name}")

    path = _PROJECT_ROOT / "prompts" / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(path)

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Prompt file is not a valid YAML mapping: {path}")
    return PromptConfig(**data)
