"""Intents (the task): the page shows this week's number and says plainly when cloud hid the rest; weak
results are shown; it names places, not firms; it carries the Copernicus credit, loads fast and asks no
other server for anything.

Fixtures are real: the rows of data/weekly.csv for November and December 2026.
"""
import re
import shutil
from pathlib import Path

import pandas as pd
import pytest

from gfs import site
from gfs.rules import ROOT, RULES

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
    loaded = ["".join(m) for m in re.findall(r'(?:src|href)="([^"]+)"|url\(([^)]+)\)|@import\s+(\S+)', html)]
    assert loaded
    for name in loaded:
        assert (out / name).resolve().is_relative_to(out.resolve()) and (out / name).is_file(), name
    assert sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) < 500_000


def filtered(tmp_path, **keep):
    """The page built from the repository's data with some real rows taken out, by file name."""
    data = shutil.copytree(ROOT / "data", tmp_path / "data")
    for name, rows in keep.items():
        table = pd.read_csv(data / f"{name}.csv", dtype={"spot": str})
        table[rows(table)].to_csv(data / f"{name}.csv", index=False)
    return site.page(data)


# RULES.md: the official line is the monthly mean of the daily toll index; a month not over yet is no month.
def test_the_official_line_uses_calendar_months_that_are_over():
    toll = pd.read_csv(ROOT / "data" / "toll_daily.csv", index_col="date").toll_index
    got = site.full_months(toll["2026-11-01":"2026-12-18"])
    assert got.round(2).to_dict() == {"2026-11": 101.44}


def test_a_reading_above_the_axis_moves_the_axis_not_the_reading():
    # crude steel in February and March 2021, on an axis that stops between them
    values = pd.Series([3111.0, 3790.0], index=["2021-02", "2021-03"])
    svg = site.chart([(values, "#000", "Crude steel")], 1500, 3500, [2500, 3500], 720, 140, "steel")
    assert ">4,500<" in svg


def test_a_road_without_data_says_so_and_prints_no_nan(tmp_path):
    html = filtered(tmp_path, lorry_pictures=lambda t: t.id != "a9_dessau")
    assert '<th>A 9 near Dessau</th><td class="n">not enough data</td>' in html
    assert not re.search(r"\bnan\b", html)


def test_no_lorry_pictures_at_all_still_builds_and_says_so(tmp_path):
    html = filtered(tmp_path, lorry_pictures=lambda t: t.usable < 0)
    assert "Satellite: not enough data." in html
    assert "not enough data for truck toll index" in html
    assert not re.search(r"\bnan\b", html)


def test_a_history_of_cloud_only_is_not_called_clear():
    weekly = pd.read_csv(FIXTURES / "weekly_2026-11.csv")
    assert site.this_week(weekly[weekly.week >= "2026-12-07"]) == (None, "2026-12-07")


def test_every_week_of_the_table_has_one_square_that_tells_its_reading():
    weekly = pd.read_csv(FIXTURES / "weekly_2026-11.csv")
    for slim in (False, True):
        squares = re.findall(r'<rect class="(c\d)"[^>]*><title>([^<]*)</title>', site.week_grid(weekly, slim))
        assert len(squares) == len(weekly)
        assert squares[3] == ("c3", "23 November 2026: 9 of 11 looks hot")
        assert squares[-1] == ("c0", "21 December 2026: no clear picture")


def test_a_middle_value_keeps_its_half():
    assert (site.middle(pd.Series([120, 121])), site.middle(pd.Series([207]))) == ("120.5", "207")


# The task: a series with nothing to show says so; it does not break the page.
@pytest.mark.parametrize("name, keep, says", [
    ("toll_daily", lambda t: t.date.between("2026-12-01", "2026-12-18"), "Official index: not enough data."),  # December is not over
    ("crude_steel_kt", lambda t: t.month < "0", "Crude steel: not enough data."),
])
def test_an_official_series_without_a_single_month_still_builds_and_says_so(tmp_path, name, keep, says):
    html = filtered(tmp_path, **{name: keep})
    assert says in html
    assert not re.search(r"\bnan\b", html)


def day_note(*dates):
    lorry = pd.read_csv(ROOT / "data" / "lorry_pictures.csv")
    toll = pd.read_csv(ROOT / "data" / "toll_daily.csv", index_col="date").toll_index
    # every picture stays in, for the base year's middle counts; the toll keeps only these days
    return site.day_note(lorry, toll[list(dates)])


def test_a_correlation_that_does_not_exist_is_named_and_not_printed_as_nan():
    # the toll index was 109.0 on both days
    note = day_note("2024-09-20", "2026-08-03")
    assert "official index: not enough data;" in note and not re.search(r"\bnan\b", note)


def test_one_workday_only_does_not_hide_the_result_over_all_days():
    # 1 May 2024 is a holiday (index 22.4), 20 September 2024 is not (109.0): two points, rising together
    note = day_note("2024-05-01", "2024-09-20")
    assert "official index: 1.00;" in note and note.endswith("around them: not enough data.")
