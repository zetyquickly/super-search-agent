"""Per-model prices (USD per million tokens) and cost from API usage."""

from __future__ import annotations

# input, output, cache read; a 5-minute cache write costs 1.25x input.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}


def cost(
    model: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
) -> float:
    key = next((k for k in PRICES if model.startswith(k)), None)
    if key is None:
        return float("nan")
    p_in, p_out, p_read = PRICES[key]
    return (
        input_tokens * p_in
        + output_tokens * p_out
        + cache_write_tokens * p_in * 1.25
        + cache_read_tokens * p_read
    ) / 1e6


def usage_cost(model: str, usage) -> float:
    return cost(
        model,
        usage.input_tokens,
        usage.output_tokens,
        getattr(usage, "cache_creation_input_tokens", 0) or 0,
        getattr(usage, "cache_read_input_tokens", 0) or 0,
    )
