"""Program entry point: translates prompts into function calls.

Use:
    uv run python -m src [--functions_definition PATH]
    [--input PATH] [--output PATH]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from llm_sdk import Small_LLM_Model

from src.loaders import (
    InputFileError,
    load_functions_definition,
    load_test_prompts,
)
from src.pipeline import generate_function_call
from src.vocabulary import Vocabulary

DEFAULT_FUNCTIONS_PATH = Path("data/input/functions_definition.json")
DEFAULT_INPUT_PATH = Path("data/input/function_calling_tests.json")
DEFAULT_OUTPUT_PATH = Path("data/output/function_calling_results.json")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Defines and parses the program's command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="call-me-maybe",
        description="Translate natural language questions"
                    " into JSON function calls."
    )
    parser.add_argument(
        "--functions_definition",
        type=Path,
        default=DEFAULT_FUNCTIONS_PATH,
        help="Path to the funciton definition file.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="Path to the test prompts file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Path to write the output.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Main entry point. Returns the process exit code."""
    args = parse_args(argv)

    try:
        functions = load_functions_definition(args.functions_definition)
        prompts = load_test_prompts(args.input)
    except InputFileError as exc:
        print(f"Error reading the input files: {exc}", file=sys.stderr)
        return 1

    if not functions:
        print("Error: function definition is empty.", file=sys.stderr)
        return 1

    print("Loading the model (this may take a while the first time)...")
    try:
        model = Small_LLM_Model()
    except Exception as exc:
        print(f"Error loading the model: {exc}", file=sys.stderr)
        return 1

    vocab = Vocabulary(model.get_path_to_vocab_file())

    results: list[dict[str, object]] = []
    skipped = 0

    for test_prompt in prompts:
        try:
            result = generate_function_call(
                model, vocab, functions, test_prompt.prompt
            )
            results.append(result)
            print(f"OK: {test_prompt.prompt!r} -> {result['name']}")
        except Exception as exc:
            skipped += 1
            print(
                f"WARNING: could not be processed"
                f" {test_prompt.prompt!r}: {exc}",
                file=sys.stderr,
            )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(
        f"\nFinished: {len(results)} ok, {skipped} skipped. "
        f"Output: {args.output}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
