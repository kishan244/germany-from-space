"""Is a furnace hot, and since when has it been dark."""
import numpy as np
from rasterio.warp import transform

from . import scenes
from .rules import RULES

R = RULES["heat"]


def hot_mask(b12, b11):
    return (b12 > R["b12_min"]) & (b12 > R["b12_over_b11"] * b11)


def spot_boxes(site):
    """The box around each furnace, or the works box, as longitude and latitude."""
    if "box" in site:
        return {"site": site["box"]}
    out = {}
    for name, (lat, lon) in site["spots"].items():
        half = R["box_m"] / 2
        dlat, dlon = half / 111_320, half / (111_320 * np.cos(np.radians(lat)))
        out[name] = [lon - dlon, lat - dlat, lon + dlon, lat + dlat]
    return out


def disc(bounds, crs, shape, lat, lon, radius, res=20):
    """Pixels whose centre is within `radius` metres of a furnace."""
    (x,), (y,) = transform("EPSG:4326", crs, [lon], [lat])
    rows, cols = np.indices(shape)
    east = bounds[0] + (cols + 0.5) * res - x
    north = bounds[3] - (rows + 0.5) * res - y
    return east**2 + north**2 <= radius**2


def read_site(site, items):
    """One row per spot for one day; `items` are that day's pictures, best first."""
    rows = []
    for spot, box in spot_boxes(site).items():
        for item in items:
            crs, bounds = scenes.grid(item, box)
            scl = scenes.window(item, "scl", bounds, crs, 20)
            if (scl == 0).mean() < 0.05:
                break
        else:
            continue  # no picture of that day covers the spot
        b12 = scenes.reflectance(item, "swir22", bounds, crs, 20)
        b11 = scenes.reflectance(item, "swir16", bounds, crs, 20)
        hot = hot_mask(b12, b11)
        if spot != "site":
            hot &= disc(bounds, crs, hot.shape, *site["spots"][spot], R["spot_radius_m"])
        cloud = np.isin(scl, scenes.CLOUDY).mean()
        rows.append({"id": site["id"], "spot": spot, "cloud": round(float(cloud), 3),
                     "clear": int(cloud < R["max_local_cloud"]), "hot_pixels": int(hot.sum())})
    return rows


def alarms(clear_pictures, dark_in_a_row):
    """(first dark day, last dark day) of every run long enough to call the furnace off.

    `clear_pictures` is a date-sorted list of (day, hot_pixels) from clear pictures only.
    """
    out, run = [], []
    for day, hot in [*clear_pictures, (None, 1)]:
        if hot:
            if len(run) >= dark_in_a_row:
                out.append((run[0], run[-1]))
            run = []
        else:
            run.append(day)
    return out


def score(pictures, stops, dark_in_a_row):
    """Hits, misses, cloud gaps and false alarms for one spot.

    `pictures` is a date-sorted list of (day, hot_pixels) from clear pictures, `stops` the published
    stoppages of that spot as (from, to).
    """
    found = alarms(pictures, dark_in_a_row)
    overlaps = lambda a, b: a[0] <= b[1] and b[0] <= a[1]
    out = {"hit": [], "miss": [], "cloud_gap": [], "false_alarm": [a for a in found
                                                               if not any(overlaps(a, s) for s in stops)]}
    for stop in stops:
        if any(overlaps(a, stop) for a in found):
            out["hit"].append(stop)
        elif sum(stop[0] <= day <= stop[1] for day, _ in pictures) < dark_in_a_row:
            out["cloud_gap"].append(stop)
        else:
            out["miss"].append(stop)
    return out
