"""A wrapper for the `vocab.json` file of a model's tokenizer.

Byte-level BPE tokenizers (such as the one used by Qwen) do not store text
verbatim in `vocab.json`; instead, each byte is represented by a specific
Unicode character (for example, a space is stored as 'Ġ', and a line
break as 'Ċ'). This class provides access to both the "raw" text
(as it appears in `vocab.json`— useful for comparisons with literal
text that lacks spaces, such as function names)
and the actual bytes that each token represents (which are necessary for
reconstructing human-readable text, such as the contents of JSON strings).
"""

from __future__ import annotations

import json
from pathlib import Path


def _build_byte_to_unicode() -> dict[int, str]:
    """Replicates the byte-to-unicode mapping used by GPT-2-style BPE
    tokenizers (including Qwen). It is a fixed and
    publicly documented mapping."""
    bs = (
        list(range(ord("!"), ord("~") + 1))
        + list(range(ord("¡"), ord("¬") + 1))
        + list(range(ord("®"), ord("ÿ") + 1))
    )
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return dict(zip(bs, (chr(c) for c in cs)))


_BYTE_TO_UNICODE = _build_byte_to_unicode()
_UNICODE_TO_BYTE = {ch: b for b, ch in _BYTE_TO_UNICODE.items()}


class Vocabulary:
    """Provides quick access to the relationship between
    token text and token ID."""

    def __init__(self, vocab_path: Path | str) -> None:
        with open(vocab_path, "r", encoding="utf-8") as f:
            self._token_to_id: dict[str, int] = json.load(f)

        self._id_to_token: dict[int, str] = {
            token_id: text for text, token_id in self._token_to_id.items()
        }

    def text_of(self, token_id: int) -> str | None:
        """'Raw' text of the token (as it appears in vocab.json), or None
        if the ID has no known text"""
        return self._id_to_token.get(token_id)

    def bytes_of(self, token_id: int) -> bytes:
        """Actual bytes (UTF-8) representing this token, reversing the
        byte-level BPE encoding. Useful for reconstructing readable text."""
        text = self.text_of(token_id)
        if text is None:
            return b""
        try:
            return bytes(_UNICODE_TO_BYTE[ch] for ch in text)
        except KeyError:
            return text.encode("utf-8")

    def known_token_ids(self) -> list[int]:
        """All token IDs that have known text."""
        return list(self._id_to_token.keys())

    def __len__(self) -> int:
        return len(self._id_to_token)
