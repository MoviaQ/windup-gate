"""Shared helpers for local benchmark scripts."""

import math
import platform
import resource


def percentile(values: list[float], percent: float) -> float:
    """Nearest-rank percentile on sorted samples."""
    if not values:
        raise ValueError("values must not be empty")
    if not math.isfinite(percent) or not 0 <= percent <= 100:
        raise ValueError("percent must be finite and between 0 and 100")
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil(percent / 100 * len(ordered)) - 1))
    return ordered[index]


def memory_mb() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes; Linux reports KiB.
    return usage / (1024 * 1024) if platform.system() == "Darwin" else usage / 1024
