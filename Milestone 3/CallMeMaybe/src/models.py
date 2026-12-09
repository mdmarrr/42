"""Pydantic models that describe the project's input files.

- functions_definition.json: functions that the LLM can choose to call.
- function_calling_tests.json: natural language prompts to be processed.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ParameterSpec(BaseModel):
    """Describes a function parameter: for now, only its JSON type"""

    type: str = Field(
        ..., description="JSON, ex. 'number', 'string', 'boolean'."
    )


class ReturnSpec(BaseModel):
    """Describe the return type of a function."""

    type: str


class FunctionDefinition(BaseModel):
    """A function that the LLM can choose to call."""

    name: str
    description: str
    parameters: dict[str, ParameterSpec] = Field(default_factory=dict)
    returns: ReturnSpec


class TestPrompt(BaseModel):
    """A natural language prompt to be translated into a function call."""

    prompt: str
