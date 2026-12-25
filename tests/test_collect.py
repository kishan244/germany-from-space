"""Intent (bug fix): a day that could not be read is read by the next run, however old it is.

The dates are two real picture days of the A 2 stretch: the network dropped on the first history run,
2025-06-30 failed and 2025-07-19 was read.
"""
import pandas as pd

from gfs import __main__ as app
from gfs import scenes


def test_a_failed_day_older_than_the_newest_one_is_read_again(monkeypatch, tmp_path):
    days = {"2025-06-30": [], "2025-07-19": []}
    monkeypatch.setattr(app, "DATA", tmp_path)
    monkeypatch.setattr(scenes, "search", lambda box, start, end, cloud: {
        d: [d] for d in days if start <= d <= end})
    offline = {"2025-06-30"}

    def read(place, items):
        if items[0] in offline:
            raise OSError("nodename nor servname provided")
        return {"id": place["id"], "usable": 1}

    def run():
        app.collect("lorry.csv", [{"id": "a2_oelde"}], {"since": "2023-01-01", "max_scene_cloud": 30},
                    lambda place: None, read, 1, "2025-07-31")
        return list(pd.read_csv(tmp_path / "lorry.csv").date)

    assert run() == ["2025-07-19"]
    offline.clear()
    assert run() == ["2025-06-30", "2025-07-19"]
