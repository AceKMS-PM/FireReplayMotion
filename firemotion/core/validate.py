"""The single validator for cuts and ops.

No FFmpeg, no session state, no file I/O: the caller passes the duration.
The validator raises `ValidationError`; callers decide how to surface it.
"""
from __future__ import annotations

from typing import Any, Iterable

SUPPORTED_OPS = frozenset({"text", "zoom", "polish", "fade", "loudnorm"})
POSITIONS = ("top", "center", "bottom")


class ValidationError(ValueError):
    """A cut or op that must not enter the plan."""


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def validate_cut(cut: Any, duration: float) -> list[float]:
    """Return a clean [start, end] or raise. Bounds are rounded to 10 ms."""
    if not (isinstance(cut, (list, tuple)) and len(cut) == 2):
        raise ValidationError(f"cut must be [start, end], got {cut!r}")
    start, end = cut
    if not (is_number(start) and is_number(end)):
        raise ValidationError(f"cut bounds must be numbers, got {cut!r}")
    if not (0 <= start < end <= duration):
        raise ValidationError(
            f"cut {start}..{end} must satisfy 0 <= start < end <= {duration}")
    return [round(float(start), 2), round(float(end), 2)]


def validate_cuts(cuts: Iterable[Any] | None, duration: float) -> list[list[float]]:
    if not cuts:
        return []
    return [validate_cut(cut, duration) for cut in cuts]


def _validate_window(op: dict[str, Any], duration: float, name: str) -> None:
    start, end = op.get("start"), op.get("end")
    if not (is_number(start) and is_number(end)):
        raise ValidationError(f"{name} needs numeric start and end")
    if not (0 <= start < end <= duration):
        raise ValidationError(
            f"{name} window {start}..{end} must satisfy "
            f"0 <= start < end <= {duration}")
    op["start"] = round(float(start), 2)
    op["end"] = round(float(end), 2)


def _validate_polish_window(op: dict[str, Any], duration: float) -> None:
    start = op.get("start", 0.0)
    end = op.get("end")
    if not is_number(start):
        raise ValidationError("polish start must be a number")
    if end is not None:
        if not is_number(end):
            raise ValidationError("polish end must be a number or null")
        if not (0 <= start < end <= duration):
            raise ValidationError(
                f"polish window {start}..{end} must satisfy "
                f"0 <= start < end <= {duration}")
        op["end"] = round(float(end), 2)
    elif not (0 <= start <= duration):
        raise ValidationError(f"polish start {start} is outside 0..{duration}")
    op["start"] = round(float(start), 2)
    op.setdefault("end", None)


def validate_op(op: Any, duration: float) -> dict[str, Any]:
    """Return a normalised copy of `op` or raise `ValidationError`."""
    if not isinstance(op, dict):
        raise ValidationError(f"op must be an object, got {op!r}")

    name = op.get("op")
    if name not in SUPPORTED_OPS:
        allowed = ", ".join(sorted(SUPPORTED_OPS))
        raise ValidationError(f"unknown op {name!r} (allowed: {allowed})")

    out = dict(op)

    if name in ("text", "zoom", "fade"):
        _validate_window(out, duration, name)
    elif name == "polish":
        _validate_polish_window(out, duration)

    if name == "text":
        text = out.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValidationError("text op needs a non-empty 'text'")
        if len(text) > 200:
            raise ValidationError("text is limited to 200 characters")
        position = out.get("position", "top")
        if position not in POSITIONS:
            raise ValidationError(f"position must be one of {POSITIONS}")
        out["position"] = position
        out["size"] = int(_clamp(float(out.get("size", 60)), 12, 200))
    elif name == "zoom":
        rect = out.get("rect")
        if (not isinstance(rect, (list, tuple)) or len(rect) != 4
                or not all(is_number(value) and 0 <= value <= 1
                           for value in rect)):
            raise ValidationError("zoom rect must be [x, y, w, h] in 0..1")
        if rect[2] * rect[3] > 1.0:
            raise ValidationError("zoom rect area must be <= 1.0")
        out["rect"] = [float(value) for value in rect]
    elif name == "polish":
        knobs = [key for key in ("saturation", "brightness", "contrast")
                 if key in out]
        if not knobs:
            raise ValidationError(
                "polish needs at least one of saturation/brightness/contrast")
        for key in knobs:
            if not is_number(out[key]):
                raise ValidationError(f"polish {key} must be a number")
    elif name == "fade":
        out["dur"] = round(
            _clamp(float(out.get("dur", 1.0)), 0.1, 10.0), 2)
    # loudnorm takes no parameters

    return out


def validate_ops(ops: Iterable[Any] | None, duration: float) -> list[dict[str, Any]]:
    if not ops:
        return []
    return [validate_op(op, duration) for op in ops]
