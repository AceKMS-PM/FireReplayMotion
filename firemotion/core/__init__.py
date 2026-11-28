"""Core contracts: the artifacts that survive a chat session."""

from .edl import build_plan, merge_cuts, segments_from_cuts
from .model import Plan, Proposal
from .validate import (
    SUPPORTED_OPS,
    ValidationError,
    validate_cut,
    validate_cuts,
    validate_op,
    validate_ops,
)

__all__ = [
    "Plan",
    "Proposal",
    "SUPPORTED_OPS",
    "ValidationError",
    "build_plan",
    "merge_cuts",
    "segments_from_cuts",
    "validate_cut",
    "validate_cuts",
    "validate_op",
    "validate_ops",
]
