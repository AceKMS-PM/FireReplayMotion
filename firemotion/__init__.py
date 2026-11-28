"""Braise — local video post-production, CLI-first.

`firemotion.core` is the durable, testable part: it models the edit contract
and does the arithmetic. It starts no process, calls no FFmpeg and knows no
HTTP.

`firemotion.cli` is the process-facing shell: it reads files, probes tools and
optionally starts the local brain. The web UI uses the same core, not a second
pipeline.
"""

__all__ = ["core"]
