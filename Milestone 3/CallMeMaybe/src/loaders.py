"""Functions for loading and validating the project's input JSON files"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from src.models import FunctionDefinition, TestPrompt


class InputFileError(Exception):
    """Error reading or validating one of the input files."""


def _read_json(path: Path) -> object:
    """Opens *path* and returns the parsed JSON, or raises an
    InputFileError."""
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as exc:
        raise InputFileError(f"File not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise InputFileError(f"File {path} doesn't contain valid"
                             f" JSON: {exc}") from exc


def load_functions_definition(path: Path) -> list[FunctionDefinition]:
    """Load and validate the function definition file."""
    raw = _read_json(path)
    if not isinstance(raw, list):
        raise InputFileError(
            f"{path} shoulf contain funciton list,"
            f" not {type(raw).__name__}."
        )

    try:
        return [FunctionDefinition.model_validate(item) for item in raw]
    except ValidationError as exc:
        raise InputFileError(f"Invalid funciton definition in"
                             f" {path}: {exc}") from exc


def load_test_prompts(path: Path) -> list[TestPrompt]:
    """CLoad and validate the test prompts file."""
    raw = _read_json(path)
    if not isinstance(raw, list):
        raise InputFileError(
            f"{path} Should contains prompt list"
            f" not {type(raw).__name__}."
        )

    try:
        return [TestPrompt.model_validate(item) for item in raw]
    except ValidationError as exc:
        raise InputFileError(f"Invalid prompt in {path}: {exc}") from exc
