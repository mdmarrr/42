"""Orchestrate the generation of a complete function call for a prompt."""

from __future__ import annotations

import json

from llm_sdk import Small_LLM_Model

from src.generation import (
    append_literal,
    generate_from_choices,
    generate_number,
    generate_string,
)
from src.models import FunctionDefinition
from src.prompting import build_chat_prompt_ids
from src.vocabulary import Vocabulary


def _build_functions_catalog(functions: list[FunctionDefinition]) -> str:
    """Readable text with all available features, for the prompt."""
    lines = []
    for fn in functions:
        params_desc = ", ".join(
            f"{name}: {spec.type}" for name, spec in fn.parameters.items()
        )
        lines.append(f"- {fn.name}({params_desc}): {fn.description}")
    return "\n".join(lines)


def generate_function_call(
    model: Small_LLM_Model,
    vocab: Vocabulary,
    functions: list[FunctionDefinition],
    prompt_text: str,
) -> dict:
    """Generates the function call (name + parameters) for *prompt_text*.

    Returns a dict {'prompt':..., 'name':..., 'parameters': {...}} ready
    to be serialized to JSON.
    """
    catalog = _build_functions_catalog(functions)
    system_content = (
        "You translate a user's question into exactly one function call, "
        "chosen from the following available functions:\n"
        f"{catalog}\n"
        "Pick the single best matching function and extract its arguments "
        "from the question."
    )

    ids = build_chat_prompt_ids(model, prompt_text, system_content)

    skeleton_start = '{"prompt": ' + json.dumps(prompt_text) + ', "name": "'
    ids = append_literal(model, ids, skeleton_start)

    names = [fn.name for fn in functions]
    ids, chosen_name = generate_from_choices(model, vocab, ids, names)
    chosen_fn = next(fn for fn in functions if fn.name == chosen_name)

    ids = append_literal(model, ids, '", "parameters": {')

    parameters: dict[str, object] = {}
    param_items = list(chosen_fn.parameters.items())

    for i, (param_name, spec) in enumerate(param_items):
        prefix = "" if i == 0 else ", "
        ids = append_literal(model, ids, f'{prefix}"{param_name}": ')
        is_last = i == len(param_items) - 1

        if spec.type == "number":
            following = "}" if is_last else ', "'
            ids, number_value = generate_number(
                model, vocab, ids, following_literal=following
            )
            parameters[param_name] = number_value
        elif spec.type == "string":
            ids = append_literal(model, ids, '"')
            ids, string_value = generate_string(model, vocab, ids)
            parameters[param_name] = string_value
        else:
            raise NotImplementedError(
                f"Unsupported parameter type {spec.type!r} for {param_name!r}"
            )

    return {
        "prompt": prompt_text,
        "name": chosen_name,
        "parameters": parameters,
    }
