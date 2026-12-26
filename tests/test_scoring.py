"""Intents (the task): report misses, cloud gaps and false alarms; write one weekly table; compare with
the simple guess "the same as last month".

All series are real: clear-picture records of the first history run (day, hot pixels within 100 m of a
furnace; lorry finds on the A 2), the statistics office's toll index and the steel association's tonnage.
"""
import pandas as pd
import pytest

from gfs import evaluate, heat, official, report

# Duisburg-Schwelgern furnace 1 around its 2021 repair (2021-07-07 to 2021-10-01).
SCHWELGERN_1 = [("2021-06-01", 1), ("2021-08-25", 0), ("2021-09-09", 0), ("2021-10-09", 8), ("2021-10-24", 11)]
REPAIR = ("2021-07-07", "2021-10-01")
# Salzgitter furnace A around its 2023 relining.
SALZGITTER_A = [("2023-07-08", 3), ("2023-08-19", 0), ("2023-09-06", 0), ("2023-09-08", 0), ("2023-09-11", 0),
                ("2023-09-16", 0), ("2023-09-28", 2)]


def test_a_stop_with_too_few_clear_pictures_is_a_cloud_gap_not_a_miss():
    result = heat.score(SCHWELGERN_1, [REPAIR], 3)
    assert result == {"hit": [], "miss": [], "cloud_gap": [REPAIR], "false_alarm": []}


def test_enough_dark_pictures_in_a_stop_are_a_hit_and_without_a_stop_a_false_alarm():
    relining = ("2023-08-16", "2023-11-27")
    assert heat.score(SALZGITTER_A, [relining], 3)["hit"] == [relining]
    assert heat.score(SALZGITTER_A, [], 3)["false_alarm"] == [("2023-08-19", "2023-09-16")]


def test_a_stop_with_enough_clear_pictures_and_no_alarm_is_a_miss():
    relining = ("2023-08-16", "2023-11-27")
    assert heat.score(SALZGITTER_A, [relining], 6)["miss"] == [relining]


def test_chance_is_the_share_of_other_periods_that_also_have_an_alarm():
    # With two dark pictures as an alarm, 08-25 to 09-09 is one. Of the 30-day periods that fit in the
    # record (from 06-01, 08-25 and 09-09) the last two touch it.
    assert report.chance(SCHWELGERN_1, [], 30, 2) == pytest.approx(2 / 3)


def test_a_week_without_a_usable_picture_is_empty_never_zero():
    heat_rows = pd.DataFrame(
        [("2021-09-09", 1, 0), ("2021-09-14", 0, 6), ("2021-10-09", 1, 8), ("2023-05-17", 0, 9)], columns=["date", "clear", "hot_pixels"]
    ).assign(id="duisburg_tk", spot="1")
    lorry_rows = pd.DataFrame(
        [("2023-02-08", 1, 255), ("2023-02-26", 0, None), ("2023-04-04", 1, 314), ("2023-04-19", 1, 285)],
        columns=["date", "usable", "finds"]).assign(id="a2_oelde")
    toll = pd.Series({"2023-02-06": 123.3, "2023-02-07": 142.0, "2023-02-08": 143.0, "2023-02-09": 136.5,
                      "2023-02-10": 113.0, "2023-02-11": 43.8, "2023-02-12": 9.9,
                      "2023-02-13": 124.1}, name="toll_index")

    table = evaluate.weekly_table(heat_rows, lorry_rows, toll)

    assert table.heat_duisburg_tk["2021-09-06"] == 0
    assert pd.isna(table.heat_duisburg_tk["2021-09-13"])  # only a cloudy picture that week
    assert table.heat_duisburg_tk["2021-10-04"] == 1
    assert table.lorry_a2_oelde["2023-02-06"] == 0.895  # 255 over the middle workday value, 285
    assert pd.isna(table.lorry_a2_oelde["2023-02-20"])
    assert table.toll_index["2023-02-06"] == 101.643
    assert pd.isna(table.toll_index["2023-02-13"])  # one day is not a week's index
    assert table.index[-1] == "2023-05-15"  # the newest picture's week, though cloud hid it
    assert pd.isna(table.heat_duisburg_tk["2023-05-15"])


def test_the_satellite_guess_never_uses_the_month_it_guesses_or_later_ones():
    steel = official.crude_steel()
    crude, oxygen = steel.crude_kt[:"2023-06"], steel.oxygen_kt[:"2023-06"]  # oxygen steel as the signal

    guesses = evaluate.nowcast(crude, oxygen).set_index("month")
    earlier = evaluate.nowcast(crude[:"2023-03"], oxygen[:"2023-03"]).set_index("month")

    assert guesses.simple["2023-03"] == 2966  # what February made
    pd.testing.assert_frame_equal(guesses.loc[earlier.index], earlier)
