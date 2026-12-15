"""Read the imagery for the construction comparison (docs/M4_COMPARISON_PROTOCOL.md).

    python comparison_data.py training      # also: validation, test
    python comparison_data.py training east  # one side only, so two can run at once

Training and validation farms need only the months behind the two pictures
Prithvi is given: June to September 2019 and June to September 2025. Test
farms need every month from January 2019 to October 2025, because V1 and V2
read the whole series. Test farms are read only after every version has
been committed.
"""
import json
import sys
import time
from pathlib import Path

import run

BEFORE = ("2019-06-01", "2019-09-30")
AFTER = ("2025-06-01", "2025-09-30")
FULL = ("2019-01-01", "2025-10-31")


def read(key, site, start, end, tries=6):
    """Earth Search sometimes fails for a moment. Months already read are kept, so trying again is cheap."""
    for attempt in range(tries):
        try:
            return run.load_composites(key, site, start, end)
        except Exception as error:   # noqa: BLE001 - any read error is worth one more try
            print(f"{key}: {error!r}, trying again", flush=True)
            time.sleep(20)
    raise RuntimeError(f"{key}: gave up after {tries} tries")


def main(role, side=None):
    sites = json.loads(Path("comparison_sites.json").read_text())
    for key, site in sites.items():
        if site["role"] != role or (side and f"_{side}_" not in key):
            continue
        started = time.time()
        windows = [FULL] if role == "test" else [BEFORE, AFTER]
        for start, end in windows:
            months, *_ = read(key, site, start, end)
            print(f"{key}: {len(months)} monthly pictures for {start} to {end}", flush=True)
        print(f"{key}: done in {time.time() - started:.0f} s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
