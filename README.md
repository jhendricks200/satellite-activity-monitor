# Facility Change Monitor

Watches strategic facilities on free Sentinel-2 satellite imagery and finds
the month each change on the ground began.

Imagery shows change on the ground. It does not show intent, and at 10 metres
a pixel it resolves buildings, earthworks and burn scars, not vehicles or
equipment. What a facility is comes from the published reporting cited for
each site in `sites.json`.

## How it works

1. **Find every pass.** `monitor/imagery.py` searches the free Earth Search
   catalogue (Element 84, Sentinel-2 L2A on AWS) for every pass over the site.
2. **Keep only clear pixels.** Each pass carries a scene classification layer.
   Pixels classed as cloud, cloud shadow, cirrus, snow or no data are dropped
   pixel by pixel. A scene's overall cloud figure is not enough: a pass rated
   3% cloudy can still have a cloud over the site.
3. **One picture per month.** `monitor/composite.py` takes the median of the
   clear views in each month. Winter months are skipped because snow hides
   the ground.
4. **Test each pixel against its own history.** `monitor/detect.py` turns
   each month into four indices (vegetation, built-up, bare soil, burn). A
   reference period gives each pixel its normal range: the median and a
   robust spread (median absolute deviation). A month more than five robust
   standard deviations away is unusual. A change is a pixel that becomes
   unusual and stays that way for at least two of the next three clear
   months, and its date is the first month of that run. Blobs under 0.3
   hectares are dropped.
5. **Pictures and a summary.** `run.py` writes a before and after view, a map
   coloured by the year each change began, and `summary.json` listing the
   scene IDs behind every month so each result can be checked in the
   Copernicus Browser.

## Run it

    pip install -r requirements.txt
    python run.py alabuga 2019-04-01 2026-11-30
    python -m pytest -q

## Status

Milestone 1: data pipeline and baseline detector on one site. Next: a learned
change detector trained and scored on the public OSCD benchmark, three more
sites, and the website.
