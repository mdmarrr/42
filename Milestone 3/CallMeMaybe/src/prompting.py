"""Constructing prompts following the Qwen3 chat format."""

from __future__ import annotations

from llm_sdk import Small_LLM_Model


def build_chat_prompt_ids(
    model: Small_LLM_Model,
    user_content: str,
    system_content: str = "You are a helpful assistant.",
) -> list[int]:
    """Construct the sequence of tokens for a single-turn chat prompt,
    leaving the assistant's turn open (ready for the model—or us—to
    continue generating its response)."""
    text = (
        "<|im_start|>system\n"
        f"{system_content}<|im_end|>\n"
        "<|im_start|>user\n"
        f"{user_content}<|im_end|>\n"
        "<|im_start|>assistant\n"
    )
    ids: list[int] = model.encode(text)[0].tolist()
    return ids
