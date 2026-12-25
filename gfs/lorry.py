"""Moving lorries on one motorway stretch in one day's picture."""
import json

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import transform_geom
from shapely.geometry import shape

from . import s2td, scenes
from .rules import ROOT, RULES

R = RULES["lorry"]
RES = 10


def road_mask(road_id, crs, bounds):
    lines = json.loads((ROOT / "data" / "roads" / f"{road_id}.geojson").read_text())["features"]
    buffered = [shape(transform_geom("EPSG:4326", crs, f["geometry"])).buffer(R["road_buffer_m"])
                for f in lines]
    size = (round((bounds[3] - bounds[1]) / RES), round((bounds[2] - bounds[0]) / RES))
    return rasterize(buffered, out_shape=size, transform=from_origin(bounds[0], bounds[3], RES, RES)) == 1


def beside(mask, metres):
    """`mask` moved `metres` at a right angle to the road's main direction, without the road itself."""
    rows, cols = np.nonzero(mask)
    _, vectors = np.linalg.eigh(np.cov(np.stack([rows, cols])))
    dr, dc = np.rint(vectors[:, 0] * metres / RES).astype(int)  # the smallest spread is across
    moved = np.zeros_like(mask)
    keep = (rows + dr >= 0) & (rows + dr < mask.shape[0]) & (cols + dc >= 0) & (cols + dc < mask.shape[1])
    moved[rows[keep] + dr, cols[keep] + dc] = True
    return moved & ~mask


def count(red, green, blue, nir, road, trees):
    """Moving vehicles inside `road`; bands are reflectance 0-1 with NaN under cloud."""
    probs = s2td.probabilities(s2td.features(red, green, blue, nir, road), trees)
    return len(s2td.find_objects(s2td.classify(probs), probs))


def read_road(road, items):
    """One row for one day, or None when no picture of that day covers the stretch."""
    for item in items:
        crs, bounds = scenes.grid(item, road["box"])
        mask = road_mask(road["id"], crs, bounds)
        scl = scenes.window(item, "scl", bounds, crs, RES)
        if (scl[mask] == 0).mean() < R["max_road_cloud"]:
            break
    else:
        return None
    hidden = np.isin(scl, scenes.CLOUDY) | (scl == 0)
    cloud = float(hidden[mask].mean())
    row = {"id": road["id"], "road_cloud": round(cloud, 3), "usable": int(cloud < R["max_road_cloud"]),
           "finds": None, "control": None}
    if row["usable"]:
        bands = []
        for asset in ("red", "green", "blue", "nir"):
            band = scenes.reflectance(item, asset, bounds, crs, RES) / 10000
            band[hidden] = np.nan
            bands.append(band)
        trees = s2td.forest()
        row["finds"] = count(*bands, mask, trees)
        row["control"] = count(*bands, beside(mask, R["control_shift_m"]), trees)
    return row
