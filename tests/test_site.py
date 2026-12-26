"""Intents (the task): the page shows this week's number and says plainly when cloud hid the rest; weak
results are shown; it names places, not firms; it carries the Copernicus credit, loads fast and asks no
other server for anything.

Fixtures are real: the rows of data/weekly.csv for November and December 2026.
"""
import re
from pathlib import Path

import pandas as pd
import pytest

from gfs import site
from gfs.rules import RULES

FIXTURES = Path(__file__).parent / "fixtures"
JUNE = ("2025-06-12", 262)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    return out, site.build(out=out).read_text(encoding="utf-8")


def test_this_week_is_the_newest_week_with_three_road_pictures_and_names_the_cloudy_days_since():
    head, gap = site.this_week(pd.read_csv(FIXTURES / "weekly_2026-11.csv"))
    # week of 23 November: lorry value 0.824 from A1, A2 and A9; heat 0.818 of 11 looks.
    # The week of 30 November has one road picture only; from 7 December nothing was clear.
    assert head == {"week": "2026-11-23", "lorries": 82, "looks": 11, "hot": 9, "roads": 3}
    assert gap == "2026-12-07"


def test_a_table_without_a_week_of_three_road_pictures_gives_no_number():
    weekly = pd.read_csv(FIXTURES / "weekly_2026-11.csv")
    assert site.this_week(weekly[weekly.week >= "2026-11-30"]) == (None, "2026-12-07")


def test_a_month_with_too_few_pictures_is_a_gap_and_not_a_zero():
    # A 2 finds from data/lorry_pictures.csv: two pictures in May 2025 and one of June.
    got = site.months(["2025-05-11", "2025-05-13", JUNE[0]], [20, 267, JUNE[1]], least=2)
    assert got.to_dict() == {"2025-05": 143.5}


# The shares the first scoring measured for the three published stoppages the alarm overlapped.
@pytest.mark.parametrize("share, expected", [(0.05, "Found"), (0.35, "Found, weakly"), (0.94, "Proves nothing")])
def test_a_hit_is_worth_only_as_much_as_the_alarm_is_rare(share, expected):
    assert site.verdict(share) == expected


def test_the_page_names_no_firm(built):
    _, html = built
    # the first word of each works' name in rules.toml is the firm, except where it is the town itself
    firms = {s["name"].split()[0] for s in RULES["steel"]} - {"Salzgitter"} | {"Salzgitter Flachstahl"}
    assert [f for f in firms if f.lower() in html.lower()] == []


def test_the_page_shows_the_weak_results_and_the_miss(built):
    # reports/scores.md: the alarm never fired for Duisburg-Huckingen, and Bremen's hit is chance level.
    _, html = built
    for result in ("Missed", "Proves nothing", "Not seen"):
        assert f"<b>{result}</b>" in html
    assert "times with no published stoppage" in html


def test_the_page_credits_copernicus_and_loads_only_its_own_files(built):
    out, html = built
    assert "Contains modified Copernicus Sentinel data" in html
    loaded = re.findall(r'(?:src|href)="([^"]+)"|url\(([^)]+)\)|@import\s+(\S+)', html)
    names = sorted("".join(m) for m in loaded)
    assert names == ["img/after.png", "img/before.png", "img/sunday.png", "img/work.png"]
    assert sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) < 500_000
