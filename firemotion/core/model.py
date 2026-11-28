"""Pure data model for the edit contract.

These objects are serialisable to JSON and independent of any transport,
process or UI. A `Proposal` is a suggestion; a `Plan` is what was accepted.
Keeping them separate is the whole trust model.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

PROPOSAL_STATUSES = ("proposed", "accepted", "rejected", "superseded")


@dataclass
class Proposal:
    """A suggested change. It never enters the plan by itself."""

    id: str
    kind: str
    status: str = "proposed"
    start: float | None = None
    end: float | None = None
    title: str = ""
    detail: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    provenance: str = "agent"

    def __post_init__(self) -> None:
        if self.status not in PROPOSAL_STATUSES:
            raise ValueError(f"unknown proposal status: {self.status!r}")

    def accept(self) -> None:
        self.status = "accepted"

    def reject(self) -> None:
        self.status = "rejected"

    def supersede(self) -> None:
        self.status = "superseded"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "status": self.status,
            "start": self.start,
            "end": self.end,
            "title": self.title,
            "detail": self.detail,
            "payload": dict(self.payload),
            "provenance": self.provenance,
        }


@dataclass
class Plan:
    """The durable edit decision list (EDL)."""

    source: str
    cuts: list[list[float]] = field(default_factory=list)
    segments: list[list[float]] = field(default_factory=list)
    ops: list[dict[str, Any]] = field(default_factory=list)
    result_duration: float = 0.0
    approved: bool = False
    version: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "approved": self.approved,
            "cuts": [list(cut) for cut in self.cuts],
            "segments": [list(segment) for segment in self.segments],
            "ops": [dict(op) for op in self.ops],
            "result_duration": round(self.result_duration, 3),
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Plan":
        return cls(
            source=data["source"],
            cuts=[list(cut) for cut in data.get("cuts", [])],
            segments=[list(segment) for segment in data.get("segments", [])],
            ops=[dict(op) for op in data.get("ops", [])],
            result_duration=float(data.get("result_duration", 0.0)),
            approved=bool(data.get("approved", False)),
            version=int(data.get("version", 1)),
        )
