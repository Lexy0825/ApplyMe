"""Token cost estimate for one model call.

The provider publishes a price per million tokens. Without a configured price
the function returns ``None``: a cost of zero would be a lie, not a saving.
"""

from __future__ import annotations


def estimate_cost_usd(
    tokens_in: int,
    tokens_out: int,
    *,
    input_per_million: float,
    output_per_million: float,
) -> float | None:
    if input_per_million <= 0 and output_per_million <= 0:
        return None
    cost = (
        max(0, int(tokens_in)) * float(input_per_million)
        + max(0, int(tokens_out)) * float(output_per_million)
    ) / 1_000_000
    return round(cost, 6)
