"""Tests for YAML prompt loading."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.prompt.loader import PromptConfig, load_prompt


def test_load_prompt_cs_agent_v1() -> None:
    config = load_prompt("cs_agent_v1")
    assert config.version == "1.0.0"
    assert config.description
    assert "Customer Support Agent" in config.system_prompt
    assert "Acme Store" in config.system_prompt


def test_load_prompt_has_required_guidelines() -> None:
    config = load_prompt("cs_agent_v1")
    assert "search_faq" in config.system_prompt
    assert "search_order_status" in config.system_prompt
    assert "Use English" in config.system_prompt


def test_load_prompt_not_found() -> None:
    with pytest.raises(FileNotFoundError):
        load_prompt("nonexistent_prompt")


def test_prompt_config_validation() -> None:
    with pytest.raises(ValidationError):
        PromptConfig(version="1.0.0", description="test")  # system_prompt missing


def test_load_prompt_path_traversal() -> None:
    with pytest.raises(ValueError, match="Invalid prompt name"):
        load_prompt("../../etc/passwd")


def test_load_prompt_empty_yaml(tmp_path: Path) -> None:
    import app.prompt.loader as loader_module

    original = loader_module._PROJECT_ROOT
    loader_module._PROJECT_ROOT = tmp_path
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "empty.yaml").write_text("")
    try:
        with pytest.raises(ValueError, match="valid YAML mapping"):
            load_prompt("empty")
    finally:
        loader_module._PROJECT_ROOT = original
