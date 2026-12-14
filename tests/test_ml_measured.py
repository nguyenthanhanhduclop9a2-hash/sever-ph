import csv
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from ml.import_measurements import _merge_registered_samples
from ml.train_measured import _real_reference_soil, _split_samples


class RegisteredSampleLabelsTests(unittest.TestCase):
    def test_import_keeps_registered_reference_labels_and_sources(self):
        calibrated = [
            {"sample_id": "D001", "reference_ph": 5.1},
            {"sample_id": "D002", "reference_ph": 6.2},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "samples.csv"
            with path.open("w", newline="", encoding="utf-8") as output:
                writer = csv.DictWriter(
                    output,
                    fieldnames=["sample_id", "reference_ph", "ph_source"],
                )
                writer.writeheader()
                writer.writerows([
                    {"sample_id": "D001", "reference_ph": "4.85",
                     "ph_source": "reference_meter"},
                    {"sample_id": "D002", "reference_ph": "7.20",
                     "ph_source": "declared"},
                ])

            samples, _ = _merge_registered_samples(path, calibrated)

        self.assertEqual(samples[0]["reference_ph"], 4.85)
        self.assertEqual(samples[0]["ph_source"], "reference_meter")
        self.assertEqual(samples[1]["reference_ph"], 7.2)
        self.assertEqual(samples[1]["ph_source"], "declared")

    def test_training_uses_only_independently_measured_soil_labels(self):
        data = pd.DataFrame([
            {"sample_id": "D001", "is_buffer": False,
             "ph_source": "reference_meter", "reference_ph": 5.0},
            {"sample_id": "D002", "is_buffer": False,
             "ph_source": "declared", "reference_ph": 6.0},
            {"sample_id": "D003", "is_buffer": False,
             "ph_source": "two_point_calibration", "reference_ph": 7.0},
            {"sample_id": "F004", "is_buffer": True,
             "ph_source": "buffer", "reference_ph": 4.0},
        ])

        measured = _real_reference_soil(data)

        self.assertEqual(measured["sample_id"].tolist(), ["D001"])

    def test_training_rejects_calibration_only_labels(self):
        data = pd.DataFrame([
            {"sample_id": "D001", "is_buffer": False,
             "ph_source": "two_point_calibration", "reference_ph": 5.0},
        ])

        with self.assertRaisesRegex(SystemExit, "reference_meter"):
            _real_reference_soil(data)

    def test_test_split_stratifies_pH_groups_without_sample_overlap(self):
        samples = pd.DataFrame({
            "sample_id": [f"S{i:02}" for i in range(12)],
            "reference_ph": [4.0] * 6 + [7.0] * 6,
        })

        train, test, stratified = _split_samples(samples, 0.25, 42)

        self.assertTrue(stratified)
        self.assertEqual(set(test["reference_ph"]), {4.0, 7.0})
        self.assertFalse(set(train["sample_id"]) & set(test["sample_id"]))


if __name__ == "__main__":
    unittest.main()
