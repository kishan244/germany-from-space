"""Intent (the task's rule): a furnace is hot where B12 is over 3000 and over 1.15 times B11.

The fixture holds the stored numbers of two real pictures of the 1 km boxes around the two
Duisburg-Schwelgern furnaces, recorded from Earth Search.
"""
import json
from pathlib import Path

import numpy as np
import pytest
from rasterio.crs import CRS

from gfs import heat, scenes
from gfs.rules import RULES

RECORDED = np.load(Path(__file__).parent / "fixtures" / "duisburg_furnaces.npz")
META = json.loads(str(RECORDED["meta"]))


def read(monkeypatch, day):
    """read_site over the recorded windows instead of the network."""
    site = next(s for s in RULES["steel"] if s["id"] == "duisburg_tk")
    rows = {}
    for spot, position in site["spots"].items():
        box = META[f"{day}_{spot}"]
        monkeypatch.setattr(scenes, "grid", lambda item, _: (CRS.from_string(box["crs"]), tuple(box["bounds"])))
        monkeypatch.setattr(scenes, "window", lambda item, asset, *_: RECORDED[f"{day}_{spot}_{asset}"])
        [rows[spot]] = heat.read_site({**site, "spots": {spot: position}}, [META[day]])
    return rows


@pytest.mark.parametrize("day, hot", [("2021-06-01", {"1": 1, "2": 9}), ("2022-04-17", {"1": 8, "2": 2})])
def test_running_furnaces_are_hot_even_where_the_item_says_the_offset_is_still_in(monkeypatch, day, hot):
    # The 2022-04-17 item says `boa_offset_applied: false`; believing it erases its hot pixels.
    rows = read(monkeypatch, day)
    assert {spot: r["hot_pixels"] for spot, r in rows.items()} == hot
    assert all(r["clear"] == 1 for r in rows.values())


def test_a_furnace_under_repair_is_dark_while_its_neighbour_is_not(monkeypatch):
    # Schwelgern 1 was being relined from 2021-07-07 to 2021-10-01; furnace 2 kept running.
    rows = read(monkeypatch, "2021-09-09")
    assert {spot: (r["clear"], r["hot_pixels"]) for spot, r in rows.items()} == {"1": (1, 0), "2": (1, 3)}


def test_a_cloudy_picture_is_not_counted_as_clear(monkeypatch):
    assert [r["clear"] for r in read(monkeypatch, "2021-09-14").values()] == [0, 0]
