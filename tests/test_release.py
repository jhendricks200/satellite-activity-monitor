"""Keep the public summary and its evidence in sync."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_readme_benchmarks():
    def record(name):
        return json.loads((ROOT / "out/m4" / f"{name}.json").read_text())

    solar = record("track_s")["all_four_farms"]
    city = record("track_b")
    fire = record("guard")["eaton_fire"]
    gpu = record("v5/v5_results")
    rows = {}
    for name, method, city_method, fire_method in [
        ("Original rules", "V1, cropland filter off", "V1 pair mode (Milestone 2)", "V1"),
        ("Revised rules", "V2", "V2 pair mode", "V2"),
        ("Prithvi tiny, CPU", "V3 Prithvi tiny", "V3 Prithvi tiny", "V3 Prithvi tiny (solar weights)"),
        ("Prithvi 100M, CPU", "V4 Prithvi 100M", "V4 Prithvi 100M", "V4 Prithvi 100M (solar weights)"),
    ]:
        rows[name] = (solar[method]["f1"], city[city_method]["all_test_pixels"]["f1"], fire[fire_method]["f1"])
    rows["Prithvi 300M, L4"] = (gpu["track_s"]["all_test_pixels"]["own weights"]["f1"],
                               gpu["track_b"]["all_test_pixels"]["own weights"]["f1"],
                               gpu["guard"]["eaton_fire"]["f1"])
    readme = (ROOT / "README.md").read_text().splitlines()
    for name, (farm, urban, eaton) in rows.items():
        assert f"| {name} | {farm:.3f} | {urban:.3f} | {eaton:.3f} |" in readme


def test_local_documentation_links():
    for doc in ("README.md", "docs/REPRODUCE.md", "docs/SOURCES.md", "docs/V5_RUN.md"):
        path = ROOT / doc
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text()):
            if "://" not in link:
                assert (path.parent / link).exists(), (doc, link)
