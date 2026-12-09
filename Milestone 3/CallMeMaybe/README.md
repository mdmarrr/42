*This project has been created as part of the 42 curriculum by magomez-.*

# Call Me Maybe — Function Calling with a Small LLM

## Description

This project turns a natural-language question (e.g. *"What is the sum of
40 and 2?"*) into a structured function call in JSON format, using a small
0.6B-parameter language model (Qwen/Qwen3-0.6B) instead of a general-purpose
large model.

The core challenge is that small models are unreliable at producing valid
JSON when simply prompted to do so — they can fail 70% of the time or more.
Instead of relying on prompting alone, this project implements **constrained
decoding**: at every generation step, the model's raw logits are filtered so
that only tokens compatible with the JSON schema can be chosen. This
guarantees syntactically valid, schema-compliant JSON on every single run,
regardless of how the underlying model behaves.

Given a question and a catalog of available functions (name, parameters,
types, description), the program outputs, for every question, an object of
the form:

```json
{
  "prompt": "What is the sum of 40 and 2?",
  "name": "fn_add_numbers",
  "parameters": {"a": 40.0, "b": 2.0}
}
```

## Instructions

### Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) for dependency management
- The `llm_sdk` package, provided alongside this project and copied into
  the project root (already included in this repository).

### Installation

```bash
make install
```

This runs `uv sync`, which installs all dependencies, including `llm_sdk`
(and, transitively, `torch` and `transformers`, needed internally by
`llm_sdk` to run the model). The model weights themselves (~1.5 GB) are
downloaded automatically from the Hugging Face Hub the first time the
program runs, and cached locally afterwards.

### Running

```bash
make run
```

which is equivalent to:

```bash
uv run python -m src
```

By default this reads `data/input/functions_definition.json` and
`data/input/function_calling_tests.json`, and writes
`data/output/function_calling_results.json`. Custom paths can be given:

```bash
uv run python -m src \
  --functions_definition data/input/functions_definition.json \
  --input data/input/function_calling_tests.json \
  --output data/output/function_calling_results.json
```

- `make debug` — runs the program under Python's `pdb` debugger.
- `make clean` — removes `__pycache__`, `.mypy_cache` and generated output.
- `make lint` — runs `flake8` and `mypy` with the required flags.
- `make lint-strict` — runs `flake8` and `mypy --strict`.

## Algorithm

The program builds the JSON incrementally, token by token, interleaving
two kinds of content:

1. **Skeleton tokens** — parts of the JSON we already know for certain
   (`{"prompt": "...", "name": "`, the commas, the closing braces, the
   opening/closing quotes). These are tokenized directly with the model's
   own tokenizer and appended to the token sequence. No decision is made
   here, so no logits are requested — this keeps the process fast.

2. **Decision tokens** — the function name and each parameter's value.
   Here, at every generation step, the model's logits
   (`get_logits_from_input_ids`) are requested for the *entire* vocabulary
   (~151,936 possible tokens), and every token is checked against a
   validity rule *specific to what is being generated*:

   - **Function name** (`generate_from_choices`): a token is valid only if
     appending it keeps the generated text a prefix of at least one of the
     candidate function names. As soon as only one candidate remains, the
     rest of its name is appended directly (no further logits needed).
   - **Number** (`generate_number`): a token is valid only if it keeps the
     generated text a valid JSON number prefix (optional leading `-`,
     digits, at most one `.`). The model is also allowed, once a complete
     number has been generated, to "choose" to continue with the JSON
     skeleton text that is known to come next (e.g. `}` or `, "`) — this is
     how the algorithm knows when to stop without ever guessing wrong.
   - **String** (`generate_string`): a token is valid if its content
     contains none of `"`, `\`, or control characters (newline, tab,
     carriage return). Generation stops as soon as the model produces a
     literal `"` token.

Among all valid tokens at a given step, the one with the highest logit is
selected (greedy decoding) — invalid tokens are effectively given a logit
of `-infinity` by being excluded from consideration entirely, which is
functionally equivalent to the masking approach described in the subject.

Only the tokens that are actually *decisions* go through this filtering;
tokens we already know (brace characters, field names, quotes, commas) are
inserted directly, without ever calling the model to generate them. This
was a deliberate performance optimisation (see Design Decisions below).

### Byte-level tokenization detail

Qwen's tokenizer is a byte-level BPE tokenizer: it does not store raw
characters in `vocab.json`, but a reversible mapping from each byte to a
printable unicode character (space becomes `Ġ`, newline becomes `Ċ`, etc. —
the same scheme used by GPT-2). The `Vocabulary` class exposes both the
"raw" text of a token (as it appears in `vocab.json`, used to compare
function names and JSON structural characters, which are mostly ASCII and
map to themselves) and the token's real UTF-8 bytes (`bytes_of`), which are
used when reconstructing free-form string content such as names or
sentences extracted from the question — this is what allows generated
strings to contain real spaces instead of literal `Ġ` characters.

## Design Decisions

- **Chat template.** Qwen3-0.6B is an instruction-tuned chat model. Early
  experiments with plain, unformatted prompts produced erratic results
  (e.g. a model asked to extract a number produced a 20-digit garbage
  value). Wrapping every prompt in Qwen's chat format
  (`<|im_start|>system ... <|im_start|>user ... <|im_start|>assistant`)
  made the model's behaviour dramatically more reliable. These special
  control tokens live outside `vocab.json` (ids 151643–151935), so they can
  never be accidentally produced during constrained decoding, which only
  ever samples from `vocab.json`'s known tokens.
- **Giving the model real context, not isolated questions.** Asking the
  model a value "in isolation" (e.g. *"give me the first number, nothing
  else"*) performed poorly, because the model had no sense of *why* it
  should stop. Instead, the JSON is built incrementally and the model
  always sees the JSON constructed so far as part of its prompt (e.g.
  `{"name": "fn_add_numbers", "parameters": {"a": `) before generating the
  next value — this mirrors how the subject describes the generation
  pipeline (each generated token is added back to the prompt).
- **Pydantic for input validation.** `functions_definition.json` and
  `function_calling_tests.json` are parsed into pydantic models
  (`FunctionDefinition`, `TestPrompt`), which gives precise, descriptive
  errors on malformed input instead of silent failures or cryptic
  `KeyError`s deep in the pipeline.
- **Loop detection for string generation.** On harder prompts (e.g.
  extracting a regular expression), the small model occasionally gets
  stuck repeating a short pattern indefinitely instead of closing the
  string. `generate_string` detects a short repeating tail in the
  generated text and, when found, closes the string early rather than
  running to the character limit or looping forever. This keeps the
  output 100% valid JSON even in the rare cases where the *content*
  extracted is imperfect — trading a small amount of accuracy on hard
  cases for complete robustness.
- **No full vocabulary pre-filtering structure.** For each decision step,
  every one of the ~151,643 known tokens is checked against the current
  validity rule. This is a brute-force approach, but it is simple, clearly
  correct, and fast enough in practice for short decisions (function
  names, numbers, short strings) — see Performance Analysis.
- **`llm_sdk.decode()` is not used in the core pipeline.** The program
  tracks generated values directly as Python objects (`float`, `str`)
  while building the token sequence, rather than decoding token ids back
  to text. `decode()` was only used during early manual exploration of the
  tokenizer, not in `src/`.

## Performance Analysis

On the 11 sample prompts in `data/input/function_calling_tests.json`:

- **JSON validity: 100%** — every run produces a fully parseable JSON file
  matching the required schema (`prompt`, `name`, `parameters` keys, with
  types matching `functions_definition.json`). The constrained decoding
  approach makes invalid JSON structurally impossible.
- **Function + argument accuracy: 9/11 fully correct**, with the remaining
  2 selecting the correct function and correctly extracting the
  string arguments, but generating an imperfect regular expression for the
  `regex` parameter (caught by the loop-detection safeguard rather than
  crashing or looping forever).
- **Speed:** all 11 prompts complete in well under 5 minutes on CPU (no
  GPU required), typically within 1-2 minutes depending on hardware.

## Challenges Faced

- **Prompt format sensitivity.** The single biggest improvement in
  reliability came from switching from plain-text prompts to Qwen's chat
  template — see Design Decisions.
- **Reconstructing text from byte-level BPE tokens.** Early versions of
  string generation produced literal `Ġ` characters instead of spaces,
  because the raw token text from `vocab.json` is not the actual text —
  it needed to be converted back through the byte-to-unicode mapping used
  by GPT-2-style tokenizers.
- **Degenerate repetition loops.** Generating a regular expression (a
  fairly abstract, structured piece of text) occasionally caused the
  model to get stuck in a repeating loop. This was solved with a
  tail-repetition detector that force-closes the string rather than
  letting generation run unbounded.

## Testing Strategy

The project was built incrementally and tested at each layer in isolation
before integration, using small throwaway scripts (not part of the
graded submission):

1. Input loading and pydantic validation, tested against the real
   `data/input/` files, including error cases (missing file, malformed
   JSON, missing fields).
2. Each constrained-decoding primitive (`generate_from_choices`,
   `generate_number`, `generate_string`) was tested in isolation against
   hand-written prompts before being combined.
3. The full pipeline (`generate_function_call`) was tested against all 11
   provided prompts together, end to end.
4. The CLI entry point (`src/__main__.py`) was tested with default paths,
   custom paths (`--functions_definition`, `--input`, `--output`), and
   deliberately broken input (a non-existent file) to confirm graceful
   error handling and a non-zero exit code instead of a crash.
5. `make lint` (flake8 + mypy with the required flags) is run after every
   change to catch style and typing issues early.

## Example Usage

```bash
$ make run
Charging model (can last time the first time)...
OK: 'What is the sum of 2 and 3?' -> fn_add_numbers
OK: 'Greet john' -> fn_greet
OK: "Reverse the string 'hello'" -> fn_reverse_string
...
Terminado: 11 ok, 0 skipped. Output: data/output/function_calling_results.json
```

Resulting `data/output/function_calling_results.json` (excerpt):

```json
[
  {
    "prompt": "What is the sum of 2 and 3?",
    "name": "fn_add_numbers",
    "parameters": {"a": 2.0, "b": 3.0}
  },
  {
    "prompt": "Greet john",
    "name": "fn_greet",
    "parameters": {"name": "john"}
  }
]
```

## Resources

- [Hugging Face Transformers documentation](https://huggingface.co/docs/transformers)
- [Qwen3 model card](https://huggingface.co/Qwen/Qwen3-0.6B)
- [BPE tokenization (GPT-2 byte-level encoding)](https://github.com/openai/gpt-2/blob/master/src/encoder.py)
- [Pydantic documentation](https://docs.pydantic.dev/)
- [uv documentation](https://docs.astral.sh/uv/)
- JSON specification: [json.org](https://www.json.org/)

### AI Usage

An AI assistant (Claude) was used throughout this project as a learning
and pair-programming aid, not as a replacement for understanding the
code. Specifically, it was used to:

- Explain the concepts of function calling and constrained decoding
  before any code was written.
- Debug issues as they came up (e.g. the byte-level tokenization bug that
  caused literal `Ġ` characters to appear in generated strings, and a
  degenerate repetition loop when generating a regular expression).
