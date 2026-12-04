"""Check KMS ftrace task names, flip pairing and unflipped scan slots."""
import gzip
from pathlib import Path
import runpy
import tempfile
import unittest


reducer = runpy.run_path(str(Path(__file__).with_name("reduce-dynamic-motion.py")))
read_kms = reducer["read_kms"]


class KmsTraceTest(unittest.TestCase):
    def test_multiword_and_singleword_tasks(self):
        lines = [
            "      scan-4 [001] ..... 1.000000: drm_vblank_event: crtc=0, seq=10, time=1000000000",
            "      scan-4 [001] ..... 1.000200: dpu_crtc_complete_flip: id=1",
            "      scan-4 [001] ..... 1.000300: drm_vblank_event_delivered: crtc=0, seq=10",
            "  eye scan-5 [003] ..... 1.014000: drm_vblank_event: crtc=0, seq=11, time=1014000000",
            "  eye scan-5 [003] ..... 1.014100: dpu_crtc_complete_flip: id=1",
            "  app scan-6 [003] ..... 1.014200: drm_vblank_event_delivered: crtc=0, seq=11",
            "  eye scan-5 [003] ..... 1.015500: drm_vblank_event_delivered: crtc=0, seq=11",
            "  eye scan-5 [003] ..... 1.028000: drm_vblank_event: crtc=0, seq=12, time=1028000000",
            "  eye scan-5 [003] ..... 1.028200: dpu_crtc_complete_flip: id=1",
            "  eye scan-5 [003] ..... 1.028300: drm_vblank_event_delivered: crtc=0, seq=12",
            "  eye scan-5 [003] ..... 1.042000: drm_vblank_event: crtc=0, seq=13, time=1042000000",
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "capture.trace.gz"
            with gzip.open(path, "wt") as trace:
                trace.write("\n".join(lines) + "\n")
            vblanks, flips = read_kms(path)
        self.assertEqual(vblanks, {10: 1000000000, 11: 1014000000, 12: 1028000000, 13: 1042000000})
        self.assertEqual(flips, {10, 12})


class Perf3Test(unittest.TestCase):
    def sample(self, before_band, combined, forced):
        return dict(
            native_pass_profiled=False, gates={"full_scan_interval": True},
            band_gpu={"n": 285}, warp_plus_band_gpu={"n": 285},
            p95_ns=dict(band_before_warp=before_band, warp_plus_band=combined, forced_native=forced),
        )

    def test_strict_paired_p95_uses_independent_native_capture(self):
        a = self.sample(4100000, 10900000, 5000000)
        b = self.sample(4099999, 10900000, 4800000)
        native_a = self.sample(None, None, 20200000)
        native_b = self.sample(None, None, 20200001)
        paired = reducer["perf3_comparison"](a, b, native_a, native_b)
        self.assertTrue(paired["band_before_warp"]["passed"])
        self.assertFalse(paired["warp_plus_band"]["passed"])
        self.assertFalse(paired["forced_native"]["passed"])
        self.assertEqual(paired["forced_native"]["before_ns"], 20200000)

    def test_controller_coverage_uses_latest_actual_state(self):
        coverage = reducer["controller_coverage"]
        self.assertEqual(coverage([8, 9, 10], {7: "3/3", 10: "0/3"}), {"3/3": 2, "0/3": 1})
        self.assertEqual(coverage([8, 9], {9: "3/3"}), {"unknown": 1, "3/3": 1})

    def test_forced_native_requires_two_rendered_hands_in_every_stereo_frame(self):
        accepted = reducer["both_hands_rendered"]
        def sample(coverage, isolated):
            return dict(native_frames=sum(coverage.values()), controller_coverage=coverage, isolated_stereo_hands=isolated)
        self.assertTrue(accepted(sample({"3/3": 288}, 288)))
        for coverage, isolated in [({}, 0), ({"0/3": 288}, 0), ({"3/3": 87, "0/3": 1}, 87),
                                   ({"unknown": 1, "3/3": 287}, 287), ({"3/3": 288}, 0)]:
            self.assertFalse(accepted(sample(coverage, isolated)))

    def test_p99_preserves_nanoseconds_at_scan_deadline(self):
        p99 = reducer["gpu_percentile_ns"]
        self.assertEqual(p99([4.0] * 98 + [13.889999, 15.0], 99), 13_889_999)
        self.assertEqual(p99([4.0] * 98 + [13.89, 15.0], 99), 13_890_000)
        self.assertIsNone(p99([], 99))

    def test_missing_split_timing_rejects_comparison(self):
        a = self.sample(4100000, 10900000, 20200000)
        b = self.sample(4000000, 10800000, 20100000)
        b["band_gpu"]["n"] -= 1
        with self.assertRaisesRegex(ValueError, "incomplete"):
            reducer["perf3_comparison"](a, b, a, b)


if __name__ == "__main__":
    unittest.main()
