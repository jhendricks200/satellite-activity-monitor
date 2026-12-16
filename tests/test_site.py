"""Check the portfolio against the same outputs readers can download."""
import hashlib
import json
import re
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
MASK = ROOT / "out/m4/v5/flag_maps_300M.npz"


class SiteEvidenceTests(unittest.TestCase):
    def test_scarlet_overlay_matches_test_scores(self):
        from build_scarlet import KEY, OUTPUT, imagery, test_layer

        site = json.loads((ROOT / "comparison_sites.json").read_text())[KEY]
        grid = imagery.site_grid(site)
        expected = test_layer(site, grid)
        with Image.open(OUTPUT / "scored.png") as overlay:
            np.testing.assert_array_equal(np.asarray(overlay), expected)
        for year in (2019, 2025):
            with Image.open(OUTPUT / f"{year}.jpg") as scene:
                self.assertEqual(scene.size, (grid["width"], grid["height"]))
        values = json.loads((SITE / "data.json").read_text())["versions"]["on_card"]["300M"]
        scores = values["track_s"]["farms"][KEY]["own weights"]
        self.assertEqual((scores["recall"], scores["false_alarm_hectares"]), (0.932, 436.4))

    def test_prediction_overlay_matches_saved_grid(self):
        svg = (SITE / "eaton-300m.svg").read_text()
        with np.load(MASK) as archive:
            saved = archive["eaton_fire_solar"]
        rendered = np.zeros_like(saved)
        height, width = saved.shape
        self.assertIn(f'viewBox="0 0 {width} {height}"', svg)
        for run in re.findall(r"M(\d+) (\d+)h(\d+)", svg):
            x, y, length = map(int, run)
            rendered[y, x:x + length] = True
        np.testing.assert_array_equal(rendered, saved)
        self.assertEqual(int(rendered.sum()), 450)
        self.assertIn(hashlib.sha256(MASK.read_bytes()).hexdigest(), (SITE / "index.html").read_text())

    def test_opening_matches_benchmark(self):
        data = json.loads((SITE / "data.json").read_text())
        run = data["versions"]["on_card"]["300M"]
        solar = run["track_s"]["all_test_pixels"]["own weights"]["f1"]
        fire = run["guard"]["eaton_fire"]
        self.assertEqual((solar, fire["f1"], fire["hit_hectares"]), (0.848, 0.002, 4.5))
        self.assertEqual(data["versions"]["guard"]["eaton_fire"]["V1"]["f1"], 0.821)
        self.assertEqual((data["monitored"][0]["first_month"], data["monitored"][0]["last_month"]),
                         ("2019-04", "2026-10"))

    def test_viewer_assets(self):
        data = json.loads((SITE / "data.json").read_text())
        for site in data["monitored"] + data["checked"]:
            for path in re.findall(r'img/[^"]+\.(?:jpg|png)', json.dumps(site)):
                self.assertTrue((SITE / path).is_file(), path)
