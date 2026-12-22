import csv
import tempfile
import unittest
from pathlib import Path

from scripts.verify_dataset import rows, sha256, validate_language


class VerifyDatasetTests(unittest.TestCase):
    def test_sha256_is_stable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.txt"
            path.write_text("FPrime-TLR\n", encoding="utf-8")
            self.assertEqual(len(sha256(path)), 64)
            self.assertEqual(sha256(path), sha256(path))

    def test_csv_header_and_duplicate_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "links.csv"
            with path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(["req_id", "file_path"])
                writer.writerow(["R-001", "Svc/A.cpp"])
            self.assertEqual(rows(path, ("req_id", "file_path")), [("R-001", "Svc/A.cpp")])

    def test_evidence_explanations_reject_cjk(self):
        with self.assertRaises(ValueError):
            validate_language([{
                "req_id": "R-001",
                "functions": [{"reason": "中文", "failure_consequence": "failure"}],
                "designs": [],
                "near_misses": [],
                "edges": [],
            }])


if __name__ == "__main__":
    unittest.main()
