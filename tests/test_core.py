"""Core unit tests — no FFmpeg, no model, no server.

Run from the repo root:
    python3 -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from firemotion.core.edl import (  # noqa: E402
    build_plan,
    merge_cuts,
    segments_from_cuts,
)
from firemotion.core.model import Plan, Proposal  # noqa: E402
from firemotion.core.validate import (  # noqa: E402
    ValidationError,
    validate_cut,
    validate_cuts,
    validate_op,
    validate_ops,
)


class TestEDL(unittest.TestCase):
    def test_merge_sorts_and_merges_overlaps(self):
        self.assertEqual(
            merge_cuts([[13, 16], [6, 9], [8, 10]], 24),
            [(6.0, 10.0), (13.0, 16.0)],
        )

    def test_merge_merges_adjacent_cuts(self):
        self.assertEqual(
            merge_cuts([[6, 9], [9, 12]], 24),
            [(6.0, 12.0)],
        )

    def test_merge_drops_invalid_without_raising(self):
        self.assertEqual(
            merge_cuts([[-1, 2], [3, 3], [5, 4], [30, 40], [6, 9]], 24),
            [(6.0, 9.0)],
        )

    def test_segments_are_the_complement(self):
        self.assertEqual(
            segments_from_cuts([(6, 9), (13, 16), (20, 23)], 24),
            [(0.0, 6.0), (9.0, 13.0), (16.0, 20.0), (23.0, 24.0)],
        )

    def test_reference_plan_matches_the_pipeline(self):
        plan = build_plan(
            "inbox/test_clip.mp4", 24.0,
            [[6, 9], [13, 16], [20, 23]],
        )
        self.assertEqual(
            plan.segments,
            [[0.0, 6.0], [9.0, 13.0], [16.0, 20.0], [23.0, 24.0]],
        )
        self.assertEqual(
            plan.cuts,
            [[6.0, 9.0], [13.0, 16.0], [20.0, 23.0]],
        )
        self.assertAlmostEqual(plan.result_duration, 15.0)

    def test_empty_cuts_keep_the_whole_video(self):
        plan = build_plan("x.mp4", 24.0, [], [])
        self.assertEqual(plan.segments, [[0.0, 24.0]])
        self.assertEqual(plan.cuts, [])
        self.assertAlmostEqual(plan.result_duration, 24.0)

    def test_overlapping_cuts_are_merged_in_the_plan(self):
        plan = build_plan("x.mp4", 24.0, [[6, 10], [8, 12]])
        self.assertEqual(plan.cuts, [[6.0, 12.0]])
        self.assertEqual(
            plan.segments, [[0.0, 6.0], [12.0, 24.0]])

    def test_plan_json_roundtrip(self):
        plan = build_plan("x.mp4", 24.0, [[6, 9]], [{"op": "loudnorm"}],
                          approved=True, version=3)
        data = plan.to_dict()
        self.assertEqual(data["version"], 3)
        self.assertTrue(data["approved"])
        self.assertEqual(Plan.from_dict(data).to_dict(), data)


class TestCuts(unittest.TestCase):
    def test_valid_cut_is_rounded_to_10ms(self):
        self.assertEqual(validate_cut([1.234, 5.678], 10), [1.23, 5.68])

    def test_invalid_cuts_are_rejected(self):
        bad = [
            [5, 2], [0, 0], [-1, 2], [0, 11], ["0", 2], [0, 2, 3], None,
            [True, 2], [0, False],
        ]
        for cut in bad:
            with self.subTest(cut=cut):
                with self.assertRaises(ValidationError):
                    validate_cut(cut, 10)

    def test_validate_cuts_keeps_order_and_rejects_bad_member(self):
        self.assertEqual(validate_cuts([[6, 9], [13, 16]], 24),
                         [[6.0, 9.0], [13.0, 16.0]])
        with self.assertRaises(ValidationError):
            validate_cuts([[6, 9], [20, 30]], 24)

    def test_none_means_no_cuts(self):
        self.assertEqual(validate_cuts(None, 24), [])


class TestOps(unittest.TestCase):
    def test_text_defaults(self):
        op = validate_op({"op": "text", "start": 0, "end": 3, "text": "Hi"}, 24)
        self.assertEqual(op["position"], "top")
        self.assertEqual(op["size"], 60)

    def test_text_is_clamped_and_bounded(self):
        op = validate_op(
            {"op": "text", "start": 0, "end": 3, "text": "x", "size": 999}, 24)
        self.assertEqual(op["size"], 200)
        with self.assertRaises(ValidationError):
            validate_op({"op": "text", "start": 0, "end": 3}, 24)
        with self.assertRaises(ValidationError):
            validate_op(
                {"op": "text", "start": 0, "end": 3, "text": "x" * 201}, 24)
        with self.assertRaises(ValidationError):
            validate_op(
                {"op": "text", "start": 0, "end": 30, "text": "x"}, 24)

    def test_zoom_rect(self):
        op = validate_op(
            {"op": "zoom", "start": 0, "end": 3, "rect": [0, 0, 1, 1]}, 24)
        self.assertEqual(op["rect"], [0.0, 0.0, 1.0, 1.0])
        with self.assertRaises(ValidationError):
            validate_op(
                {"op": "zoom", "start": 0, "end": 3, "rect": [0, 0, 2, 2]}, 24)
        with self.assertRaises(ValidationError):
            validate_op(
                {"op": "zoom", "start": 0, "end": 3, "rect": [0, 0, 1]}, 24)

    def test_fade_duration_is_clamped(self):
        self.assertEqual(
            validate_op({"op": "fade", "start": 0, "end": 3, "dur": 99}, 24)["dur"],
            10.0,
        )
        self.assertEqual(
            validate_op({"op": "fade", "start": 0, "end": 3, "dur": 0}, 24)["dur"],
            0.1,
        )
        self.assertEqual(
            validate_op({"op": "fade", "start": 0, "end": 3}, 24)["dur"],
            1.0,
        )

    def test_polish_whole_video_accepts_null_end(self):
        op = validate_op(
            {"op": "polish", "start": 0, "end": None, "saturation": 1.2}, 24)
        self.assertIsNone(op["end"])
        self.assertEqual(op["start"], 0.0)

    def test_polish_needs_a_knob(self):
        with self.assertRaises(ValidationError):
            validate_op({"op": "polish", "start": 0, "end": 3}, 24)

    def test_loudnorm_and_unknown(self):
        self.assertEqual(validate_op({"op": "loudnorm"}, 24), {"op": "loudnorm"})
        with self.assertRaises(ValidationError):
            validate_op({"op": "explode"}, 24)

    def test_validate_ops_keeps_order(self):
        ops = validate_ops(
            [{"op": "fade", "start": 0, "end": 3},
             {"op": "loudnorm"}], 24)
        self.assertEqual([op["op"] for op in ops], ["fade", "loudnorm"])


class TestProposal(unittest.TestCase):
    def test_lifecycle(self):
        proposal = Proposal(id="p1", kind="cut", start=6, end=9,
                            title="Silence 3,0 s")
        self.assertEqual(proposal.status, "proposed")
        proposal.accept()
        self.assertEqual(proposal.status, "accepted")
        proposal.reject()
        self.assertEqual(proposal.status, "rejected")
        proposal.supersede()
        self.assertEqual(proposal.status, "superseded")

    def test_unknown_status_is_refused(self):
        with self.assertRaises(ValueError):
            Proposal(id="p1", kind="cut", status="applied")

    def test_serialisation(self):
        proposal = Proposal(id="p1", kind="cut", start=6, end=9,
                            provenance="transcript")
        data = proposal.to_dict()
        self.assertEqual(data["id"], "p1")
        self.assertEqual(data["provenance"], "transcript")
        self.assertEqual(data["status"], "proposed")


if __name__ == "__main__":
    unittest.main()
