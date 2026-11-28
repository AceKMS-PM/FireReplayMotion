"""Pure EDL math: cuts in, segments out, plan assembled.

`merge_cuts` is tolerant (it drops invalid input) because it is also used
to normalise an already-validated list. `build_plan` is strict: it calls
the validator first and refuses anything malformed.
"""
from __future__ import annotations

from typing import Any, Iterable

from .model import Plan
from .validate import is_number, validate_cuts, validate_ops

EPSILON = 0.01


def merge_cuts(cuts: Iterable[Any], duration: float) -> list[tuple[float, float]]:
    """Sort cuts and merge overlaps/adjacency; silently skip invalid ones."""
    clean: list[tuple[float, float]] = []
    for cut in cuts:
        if not (isinstance(cut, (list, tuple)) and len(cut) == 2):
            continue
        start, end = cut
        if not (is_number(start) and is_number(end)):
            continue
        if not (0 <= start < end <= duration):
            continue
        clean.append((float(start), float(end)))

    clean.sort()
    merged: list[tuple[float, float]] = []
    for start, end in clean:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def segments_from_cuts(
    cuts: Iterable[tuple[float, float]], duration: float
) -> list[tuple[float, float]]:
    """Complement of the cut list: the pieces to keep."""
    segments: list[tuple[float, float]] = []
    cursor = 0.0
    for start, end in cuts:
        if start - cursor > EPSILON:
            segments.append((cursor, start))
        cursor = max(cursor, end)
    if duration - cursor > EPSILON:
        segments.append((cursor, duration))
    return segments


def build_plan(
    source: str,
    duration: float,
    cuts: Iterable[Any] | None = None,
    ops: Iterable[Any] | None = None,
    *,
    approved: bool = False,
    version: int = 1,
) -> Plan:
    """Validate, merge, and assemble the durable plan."""
    clean_cuts = validate_cuts(cuts, duration)
    merged = merge_cuts(clean_cuts, duration)
    segments = segments_from_cuts(merged, duration)
    clean_ops = validate_ops(ops, duration)
    kept = sum(end - start for start, end in segments)

    return Plan(
        source=str(source),
        cuts=[[round(start, 2), round(end, 2)] for start, end in merged],
        segments=[[round(start, 2), round(end, 2)] for start, end in segments],
        ops=clean_ops,
        result_duration=round(kept, 3),
        approved=approved,
        version=version,
    )
