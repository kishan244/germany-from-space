"""Find Sentinel-2 L2A pictures on Earth Search and read small windows of them."""
import json
import math
import time
import urllib.request

import numpy as np
import rasterio
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds

SEARCH = "https://earth-search.aws.element84.com/v1/search"
GDAL = dict(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
            GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="2")
# Scene classification: cloud shadow, medium and high cloud, thin cirrus, snow.
CLOUDY = (3, 8, 9, 10, 11)


def _post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)  # backoff for the public service's passing errors


def search(box, start, end, max_cloud):
    """All pictures over `box`, grouped by day, the newest processing of each first."""
    body = {"collections": ["sentinel-2-l2a"], "bbox": box, "limit": 100,
            "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
            "query": {"eo:cloud_cover": {"lt": max_cloud}}}
    days = {}
    while body:
        page = _post(SEARCH, body)
        for item in page["features"]:
            days.setdefault(item["properties"]["datetime"][:10], []).append(item)
        body = next((ln["body"] for ln in page["links"] if ln["rel"] == "next"), None)
    for items in days.values():
        items.sort(key=lambda i: (i["properties"].get("s2:processing_baseline", ""), i["id"]), reverse=True)
    return dict(sorted(days.items()))


def dn_offset(properties):
    """What to subtract so a stored number is surface reflectance x 10000.

    From processing baseline 04.00 the raw numbers carry +1000. Earth Search removes it from some
    files and not others, and says which in `earthsearch:boa_offset_applied`.
    """
    new = float(properties.get("s2:processing_baseline", "0")) >= 4
    return 1000 if new and not properties.get("earthsearch:boa_offset_applied", False) else 0


def window(item, asset, bounds, crs, res):
    """Pixels of one band inside `bounds` (in `crs`), resampled to `res` metres; 0 means no data."""
    shape = (round((bounds[3] - bounds[1]) / res), round((bounds[2] - bounds[0]) / res))
    with rasterio.Env(**GDAL), rasterio.open(item["assets"][asset]["href"]) as src:
        b = bounds if src.crs == crs else transform_bounds(crs, src.crs, *bounds)
        return src.read(1, window=from_bounds(*b, src.transform), out_shape=shape,
                        boundless=True, fill_value=0)


def grid(item, box):
    """The picture's own UTM system and `box` in it, snapped to the 20 m pixels."""
    with rasterio.Env(**GDAL), rasterio.open(item["assets"]["scl"]["href"]) as src:
        crs = src.crs
    west, south, east, north = transform_bounds("EPSG:4326", crs, *box)
    return crs, (math.floor(west / 20) * 20, math.floor(south / 20) * 20,
                 math.ceil(east / 20) * 20, math.ceil(north / 20) * 20)


def reflectance(item, asset, bounds, crs, res):
    """Surface reflectance x 10000 as float, NaN where there is no data."""
    raw = window(item, asset, bounds, crs, res).astype(np.float32)
    out = np.maximum(raw - dn_offset(item["properties"]), 1)
    out[raw == 0] = np.nan
    return out
