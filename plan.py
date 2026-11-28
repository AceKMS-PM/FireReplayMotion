"""plan.py — job.json → edit plan (the deterministic brain v1).

The math lives in `firemotion.core`; this script is only file I/O and the
human-readable report. The plan is the contract: only explicit, validated
cuts and ops enter it.
"""
import json
import subprocess
import sys
from pathlib import Path

from firemotion.core.edl import build_plan
from firemotion.core.validate import ValidationError


def fmt(t):
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:05.2f}"


def video_duration(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True)
    return float(r.stdout.strip())


def main():
    job = json.loads(Path("inbox/job.json").read_text())
    name = job["video"]
    source = Path(f"inbox/{name}.mp4")
    duration = video_duration(source)

    try:
        plan = build_plan(
            source=str(source),
            duration=duration,
            cuts=job.get("cuts", []),
            ops=job.get("ops", []),
        )
    except ValidationError as e:
        sys.exit(f"invalid job: {e}")

    plan_path = Path(f"plans/{name}.edl.json")
    plan_path.parent.mkdir(exist_ok=True)
    plan_path.write_text(json.dumps(plan.to_dict(), indent=2))

    print(f"PLAN for {name}")
    if not plan.cuts:
        print("  no cuts (nothing approved yet)")
    else:
        print(f"  cuts applied : {len(plan.cuts)}")
        for s, e in plan.cuts:
            print(f"    cut  {fmt(s)} -> {fmt(e)}  ({e - s:.1f}s)")
    print(f"  segments kept: {len(plan.segments)}")
    for s, e in plan.segments:
        print(f"    keep {fmt(s)} -> {fmt(e)}")
    removed = duration - plan.result_duration
    print(f"  duration: {duration:.1f}s -> {plan.result_duration:.1f}s"
          f"  ({removed:.1f}s removed)")
    print(f"\nSaved to {plan_path}")
    print("Next step: python3 review.py")


if __name__ == "__main__":
    main()
