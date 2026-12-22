import csv
import json
import tempfile
import unittest
from pathlib import Path

from uas_analyzer.core import FIELDS, ValidationError, analyze, read_log
from uas_analyzer.demo import generate
from uas_analyzer.dashboard import write_dashboard
from uas_analyzer.__main__ import main


class TestAnalyzer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.path = self.root / "demo.csv"
        generate(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self):
        with self.path.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def write(self, rows):
        with self.path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)

    def test_demo_totals(self):
        result = analyze(read_log(self.path))
        self.assertEqual(result["totals"]["flights"], 6)
        self.assertEqual(result["totals"]["duration_seconds"], 75 * 60)
        self.assertEqual(result["by_pilot_seconds"]["PILOT-A"], 22 * 60)
        self.assertEqual(result["by_aircraft_seconds"]["UAS-A"], 26 * 60)
        self.assertEqual(sum(result["by_pilot_seconds"].values()), 75 * 60)

    def test_expected_flags(self):
        result = analyze(read_log(self.path))
        codes = {f["flight_id"]: {a["code"] for a in f["flags"]} for f in result["flights"]}
        self.assertEqual(codes["DEMO-001"], set())
        self.assertEqual(codes["DEMO-002"], {"LOW_BATTERY"})
        self.assertEqual(codes["DEMO-003"], {"GPS_FIX_LOST"})
        self.assertEqual(codes["DEMO-004"], {"SAMPLE_GAP"})
        self.assertEqual(codes["DEMO-005"], {"BATTERY_JUMP"})
        self.assertEqual(codes["DEMO-006"], set())

    def test_gaps_excluded(self):
        result = analyze(read_log(self.path))
        coverage = {f["flight_id"]: f["gps_coverage_pct"] for f in result["flights"]}
        self.assertEqual(coverage["DEMO-001"], 100)
        self.assertLess(coverage["DEMO-003"], 100)
        self.assertLess(coverage["DEMO-004"], 100)

    def test_duplicate_rejected(self):
        rows = self.rows()
        self.write(rows + [rows[0]])
        with self.assertRaisesRegex(ValidationError, "duplicate"):
            read_log(self.path)

    def test_bad_numeric_rejected(self):
        rows = self.rows()
        rows[0]["battery_pct"] = "nan"
        self.write(rows)
        with self.assertRaisesRegex(ValidationError, "battery_pct"):
            read_log(self.path)

    def test_inconsistent_pilot_rejected(self):
        rows = self.rows()
        rows[0]["pilot_id"] = "OTHER"
        self.write(rows)
        with self.assertRaisesRegex(ValidationError, "inconsistent"):
            read_log(self.path)

    def test_timezone_required(self):
        rows = self.rows()
        rows[0]["timestamp_utc"] = "2025-01-01T12:00:00"
        self.write(rows)
        with self.assertRaisesRegex(ValidationError, "UTC"):
            read_log(self.path)

    def test_demo_reproducible(self):
        second = self.root / "second.csv"
        generate(second)
        self.assertEqual(second.read_bytes(), self.path.read_bytes())

    def test_html_payload_escapes_markup(self):
        data = analyze(read_log(self.path))
        data["dataset_label"] = "</script><script>alert(1)</script>"
        out = self.root / "dashboard.html"
        write_dashboard(out, data)
        self.assertNotIn("</script><script>alert(1)", out.read_text(encoding="utf-8"))
        self.assertIn("UAS Flight Log Analyzer", out.read_text(encoding="utf-8"))

    def test_cli_files(self):
        out = self.root / "output"
        self.assertEqual(main(["analyze", str(self.path), "--out", str(out)]), 0)
        self.assertEqual({p.name for p in out.iterdir()}, {"summary.json", "flights.csv", "dashboard.html"})
        self.assertEqual(json.loads((out/"summary.json").read_text())["totals"]["flights"], 6)


if __name__ == "__main__":
    unittest.main()
