import contextlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest

audit = runpy.run_path(str(Path(__file__).with_name('thermal-pair.py')))


class ThermalPair(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.a = Path(self.tmp.name) / 'a'
        self.b = Path(self.tmp.name) / 'b'

    def write(self, path, first=(65000, 60000), last=(66000, 61000), reverse=False, count=60):
        probes = ['top', 'bottom']
        if reverse:
            probes.reverse()
        lines = ['\t'.join(['slot', 'monotonic_ns', *probes])]
        for i in range(count):
            values = first if i < 30 else last
            ts = (i + 2) * 1_000_000_000 + (i % 3) * 400_000
            lines.append('\t'.join(map(str, [i, ts, *(values[::-1] if reverse else values)])))
        path.write_text('\n'.join(lines) + '\n')

    def test_inclusive_limit_and_probe_order(self):
        self.write(self.a)
        self.write(self.b, (66000, 61000), (67000, 62000), True)
        result = audit['compare'](self.a, self.b)
        self.assertTrue(result['thermal_admitted'])
        self.assertEqual(result['probes']['top']['paired_final_delta_C'], 1.0)

    def test_reject_drift_or_pair_difference_on_either_probe(self):
        self.write(self.a)
        for start, end in [((65000, 60000), (66000, 61001)), ((66000, 62001), (67000, 62001))]:
            self.write(self.b, start, end)
            self.assertFalse(audit['compare'](self.a, self.b)['thermal_admitted'])

    def test_reject_missing_or_mislabeled_samples(self):
        self.write(self.a, count=59)
        with self.assertRaises(ValueError):
            audit['read_blocks'](self.a)
        for column, value in [(0, '18'), (1, str(40 * 10**9)), (3, '')]:
            self.write(self.a)
            lines = self.a.read_text().splitlines()
            row = lines[20].split('\t')
            row[column] = value
            lines[20] = '\t'.join(row)
            self.a.write_text('\n'.join(lines))
            with self.assertRaises(ValueError):
                audit['read_blocks'](self.a)

    def test_report_separates_scan_and_boundary(self):
        self.write(self.a)
        self.write(self.b)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = audit['main'](['--scan','desktop',str(self.a),str(self.b),'--boundary',
                                  'long',str(self.a),str(self.a.with_name('missing'))])
        self.assertEqual(code, 1)
        results = json.loads(out.getvalue())
        self.assertTrue(results['short_submit_scan']['desktop']['thermal_admitted'])
        self.assertFalse(results['long_draw_boundary']['long']['thermal_admitted'])


if __name__ == '__main__':
    unittest.main()
