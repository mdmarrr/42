"""Constrained decoding blocks for the LLM."""

from __future__ import annotations

from llm_sdk import Small_LLM_Model

from src.vocabulary import Vocabulary


def append_literal(
    model: Small_LLM_Model, ids: list[int], text: str
) -> list[int]:
    """It tokenizes *text* and adds it to *ids*. This is used for the
    fixed 'skeleton' of the JSON, where no decision from the
    model is required: we already know which text goes there."""
    new_ids: list[int] = model.encode(text)[0].tolist()
    return ids + new_ids


def generate_from_choices(
    model: Small_LLM_Model,
    vocab: Vocabulary,
    ids: list[int],
    choices: list[str],
) -> tuple[list[int], str]:
    """Generate tokens until the text matches
     exactly one of the *choices*."""
    if not choices:
        raise ValueError("generate_from_choices needs at least one candidate.")

    working_ids = list(ids)
    generated = ""

    while True:
        remaining = [c for c in choices if c.startswith(generated)]
        if not remaining:
            raise RuntimeError(
                f"No candidate matches the generated text: {generated!r}"
            )

        if len(remaining) == 1:
            final_choice = remaining[0]
            suffix = final_choice[len(generated):]
            if suffix:
                working_ids = append_literal(model, working_ids, suffix)
            return working_ids, final_choice

        logits = model.get_logits_from_input_ids(working_ids)

        best_token_id: int | None = None
        best_logit = float("-inf")
        for token_id in vocab.known_token_ids():
            token_text = vocab.text_of(token_id)
            if token_text is None:
                continue
            candidate_text = generated + token_text
            if any(c.startswith(candidate_text) for c in remaining):
                if logits[token_id] > best_logit:
                    best_logit = logits[token_id]
                    best_token_id = token_id

        if best_token_id is None:
            raise RuntimeError(
                f"No valid token found to continue {generated!r}"
            )

        working_ids = working_ids + [best_token_id]
        generated += vocab.text_of(best_token_id) or ""


_NUMBER_CHARS = set("0123456789")


def _is_valid_number_prefix(text: str) -> bool:
    """Could *text* be the start of a valid JSON number?"""
    if text == "":
        return True
    if text == "-":
        return True
    i = 0
    if text[0] == "-":
        i = 1
    seen_dot = False
    if i >= len(text):
        return False
    for ch in text[i:]:
        if ch == "." and not seen_dot:
            seen_dot = True
            continue
        if ch not in _NUMBER_CHARS:
            return False
    return text[-1] != "-" and text[-1] != "."


def _is_complete_number(text: str) -> bool:
    """Is *text*, as it stands, already a complete valid JSON number?"""
    if text in ("", "-", "."):
        return False
    return _is_valid_number_prefix(text) and text[-1] != "."


def generate_number(
    model: Small_LLM_Model,
    vocab: Vocabulary,
    ids: list[int],
    following_literal: str,
    max_chars: int = 20,
) -> tuple[list[int], float]:
    """Generates a JSON number, token by token, until the model prefers
      to continue with *following_literal* (the text we know comes next)."""
    working_ids = list(ids)
    generated = ""

    while len(generated) < max_chars:
        logits = model.get_logits_from_input_ids(working_ids)

        best_token_id: int | None = None
        best_logit = float("-inf")
        best_is_stop = False

        for token_id in vocab.known_token_ids():
            token_text = vocab.text_of(token_id)
            if token_text is None:
                continue

            candidate_text = generated + token_text
            is_continue = _is_valid_number_prefix(candidate_text)
            is_stop = (
                _is_complete_number(generated)
                and following_literal.startswith(token_text)
            )

            if not is_continue and not is_stop:
                continue

            if logits[token_id] > best_logit:
                best_logit = logits[token_id]
                best_token_id = token_id
                best_is_stop = is_stop and not is_continue

        if best_token_id is None:
            raise RuntimeError(f"No valid token found for"
                               f" number {generated!r}")

        if best_is_stop:
            break

        working_ids = working_ids + [best_token_id]
        generated += vocab.text_of(best_token_id) or ""

    if not _is_complete_number(generated):
        raise RuntimeError(f"Could not generate a"
                           f" valid JSON number: {generated!r}")

    return working_ids, float(generated)


_FORBIDDEN_STRING_BYTES = {ord('"'), ord("\\"), ord("\n"),
                           ord("\r"), ord("\t")}


def _token_allowed_in_string_content(token_bytes: bytes) -> bool:
    """Can this token be part of the CONTENT of a JSON string?
    We work with the actual BYTES of the token (already decoded from the
    byte-level BPE alphabet), not with the raw text from `vocab.json`
    """
    if token_bytes == b'"':
        return False
    return not any(b in _FORBIDDEN_STRING_BYTES for b in token_bytes)


def _has_repeating_tail(
    text: str, min_period: int = 2, max_period: int = 12, repeats: int = 3
) -> bool:
    """Detects whether *text* ends with a pattern that repeats *repeats* times
    consecutively: a sign that the model is stuck in a degenerate loop"""
    for period in range(min_period, max_period + 1):
        chunk_len = period * repeats
        if len(text) < chunk_len:
            continue
        tail = text[-chunk_len:]
        unit = tail[:period]
        if unit * repeats == tail:
            return True
    return False


def generate_string(
    model: Small_LLM_Model,
    vocab: Vocabulary,
    ids: list[int],
    max_chars: int = 200,
) -> tuple[list[int], str]:
    """Generates the content of a JSON string, token by token, until the
    model chooses to close it with a quotation mark. The opening quotation mark
    must already have been added to *ids* before calling this function (it is
    part of the skeleton).

    Reconstructs the text using the actual BYTES of each token (rather than the
    raw text from `vocab.json`), ensuring that spaces and other characters are
    rendered correctly, instead of the internal 'Ġ' character used by the
    tokenizer.

    If `max_chars` is reached or a degenerate repetition loop is detected,
    the string is closed manually; the JSON remains valid, even though the
    content may be truncated in such edge cases..
    """
    working_ids = list(ids)
    generated_bytes = bytearray()

    def decoded_so_far() -> str:
        return generated_bytes.decode("utf-8", errors="ignore")

    while len(generated_bytes) < max_chars:
        if _has_repeating_tail(decoded_so_far()):
            working_ids = append_literal(model, working_ids, '"')
            return working_ids, decoded_so_far()

        logits = model.get_logits_from_input_ids(working_ids)

        best_token_id: int | None = None
        best_logit = float("-inf")
        best_is_stop = False

        for token_id in vocab.known_token_ids():
            token_text = vocab.text_of(token_id)
            if token_text is None:
                continue
            token_bytes = vocab.bytes_of(token_id)

            is_stop = token_text == '"'
            is_continue = _token_allowed_in_string_content(token_bytes)
            if not is_stop and not is_continue:
                continue

            if logits[token_id] > best_logit:
                best_logit = logits[token_id]
                best_token_id = token_id
                best_is_stop = is_stop

        if best_token_id is None:
            raise RuntimeError(f"No valid token found for"
                               f" string {decoded_so_far()!r}")

        working_ids = working_ids + [best_token_id]
        if best_is_stop:
            return working_ids, decoded_so_far()

        generated_bytes.extend(vocab.bytes_of(best_token_id))

    working_ids = append_literal(model, working_ids, '"')
    return working_ids, decoded_so_far()
