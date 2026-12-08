import json
import tempfile
import unittest
from pathlib import Path
import cv2
import numpy as np

from cad_verification.src.dataset_loader import discover_samples, load_sample
from cad_verification.src.mask_processor import extract_components
from cad_verification.src.report_generator import process_sample


class CadVerificationTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_prompt_schema_discovery_and_component_extraction(self):
        key = "demo"
        real = np.zeros((120, 140, 3), np.uint8)
        cad = real.copy()
        mask = np.zeros((120, 140), np.uint8)
        mask[10:40, 15:55] = 8
        mask[60:95, 70:115] = 255
        self.assertTrue(cv2.imwrite(str(self.root / f"{key}_Real.jpeg"), real))
        self.assertTrue(cv2.imwrite(str(self.root / f"{key}_CAD.png"), cad))
        self.assertTrue(cv2.imwrite(str(self.root / f"{key}_Mask.png"), mask))
        (self.root / f"{key}_PartNamesToPixelMap.json").write_text(
            json.dumps({"alpha": 8, "beta": 255, "occluded": 42}), encoding="utf-8"
        )

        found = discover_samples(self.root)
        self.assertEqual(len(found), 1)
        sample = load_sample(found[0])
        components = extract_components(sample.mask, sample.part_map, min_area=50, min_dim=4)
        by_name = {c["name"]: c for c in components}
        self.assertEqual(set(by_name.keys()), {"alpha", "beta", "occluded"})
        self.assertTrue(by_name["alpha"]["visible"])
        self.assertEqual(by_name["alpha"]["area"], 1200)
        self.assertTrue(by_name["beta"]["visible"])
        self.assertEqual(by_name["beta"]["area"], 1575)
        self.assertFalse(by_name["occluded"]["visible"])

    def test_stencil_r_channel_and_folder_discovery(self):
        cad = np.zeros((160, 200, 3), np.uint8)
        cv2.rectangle(cad, (20, 20), (180, 140), (120, 100, 80), -1)
        cv2.circle(cad, (65, 80), 22, (40, 180, 210), -1)
        cv2.circle(cad, (135, 80), 22, (40, 180, 210), -1)

        # Real photo shifts assembly slightly and removes the right circle (missing part).
        real = np.full((180, 220, 3), 210, np.uint8)
        cv2.rectangle(real, (28, 25), (188, 145), (130, 130, 130), -1)
        cv2.circle(real, (73, 85), 22, (165, 165, 165), -1)
        cv2.circle(real, (73, 85), 14, (90, 90, 90), 2)

        # BGR BMP mask encoding stencil IDs in the Red channel (index 2).
        mask_r = np.zeros((160, 200), np.uint8)
        mask_r[20:140, 20:180] = 1
        cv2.circle(mask_r, (65, 80), 22, 2, -1)
        cv2.circle(mask_r, (135, 80), 22, 3, -1)
        mask_bgr = np.zeros((160, 200, 3), np.uint8)
        mask_bgr[:, :, 2] = mask_r

        cv2.imwrite(str(self.root / "FG_00.png"), cad)
        cv2.imwrite(str(self.root / "BG_00.png"), real)
        cv2.imwrite(str(self.root / "Mask_00_00.bmp"), mask_bgr)
        (self.root / "0000.json").write_text(
            json.dumps(
                {
                    "Mask_00_00.bmp": [
                        {"NodeId": 0, "Name": "plate", "StencilValue": 1},
                        {"NodeId": 0, "Name": "bolt_left", "StencilValue": 2},
                        {"NodeId": 0, "Name": "bolt_right", "StencilValue": 3},
                        {"NodeId": 0, "Name": "rear_nut", "StencilValue": 4},
                    ]
                }
            ),
            encoding="utf-8",
        )

        found = discover_samples(self.root)
        self.assertEqual(len(found), 1)
        out_dir = self.root / "out"
        report, folder = process_sample(found[0], out_dir)
        self.assertEqual(report["total_components"], 4)
        by_part = {r["part_name"]: r for r in report["components"]}
        self.assertEqual(by_part["rear_nut"]["status"], "UNCERTAIN")
        self.assertEqual(by_part["bolt_right"]["status"], "ABSENT")
        self.assertIn(by_part["plate"]["status"], ("PRESENT", "UNCERTAIN"))
        self.assertTrue((folder / "annotated_cad.png").is_file())
        self.assertTrue((folder / "annotated_real.png").is_file())
        self.assertTrue((folder / "comparison.png").is_file())
        self.assertTrue((folder / "report.json").is_file())

    def test_missing_file_group_is_ignored(self):
        cv2.imwrite(str(self.root / "bad_Real.jpeg"), np.zeros((4, 4, 3), np.uint8))
        self.assertEqual(discover_samples(self.root), [])


if __name__ == "__main__":
    unittest.main()
