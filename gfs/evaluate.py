"""Weekly table and the scores, all worked out from the per-picture records."""
import numpy as np
import pandas as pd

from . import heat
from .rules import RULES


def usable_heat(pictures):
    return pictures[pictures.clear == 1].assign(hot=lambda p: (p.hot_pixels > 0).astype(float))


def usable_lorry(pictures):
    """Usable pictures with each stretch's finds divided by its middle workday value of the base year."""
    p = pictures[pictures.usable == 1].copy()
    day = pd.to_datetime(p.date)
    base = p[(day.dt.year == RULES["lorry"]["base_year"]) & (day.dt.day_of_week < 5)]
    p["value"] = p.finds / p.id.map(base.groupby("id").finds.median())
    return p


def week_of(dates):
    day = pd.to_datetime(dates)
    return (day - pd.to_timedelta(day.dt.day_of_week, unit="D")).dt.strftime("%Y-%m-%d")


def weekly_table(heat_pictures, lorry_pictures, toll):
    """One row per week. An empty cell means no usable picture: cloud, or none taken."""
    h = usable_heat(heat_pictures)
    lo = usable_lorry(lorry_pictures)
    h["week"], lo["week"] = week_of(h.date), week_of(lo.date)
    t = toll.rename_axis("date").reset_index()
    t["week"] = week_of(t.date)

    out = [h.groupby(["week", "id"]).hot.mean().unstack().add_prefix("heat_"),
           h.groupby("week").hot.mean().rename("heat_all"),
           h.groupby("week").size().rename("heat_clear_spot_pictures"),
           lo.groupby(["week", "id"]).value.mean().unstack().add_prefix("lorry_"),
           lo.groupby("week").value.mean().rename("lorry_all"),
           lo.groupby("week").size().rename("lorry_usable_pictures")]
    table = pd.concat(out, axis=1)
    # to the newest picture, usable or not: cloudy weeks show as empty rows rather than going missing
    newest = week_of(pd.concat([heat_pictures.date, lorry_pictures.date])).max()
    weeks = pd.date_range(table.index.min(), newest, freq="7D").strftime("%Y-%m-%d")
    table = table.reindex(weeks).rename_axis("week")
    # whole weeks only: a week cut short before its weekend would look like a jump in traffic
    days = t.groupby("week").toll_index.agg(["mean", "size"])
    table["toll_index"] = days["mean"][days["size"] == 7].reindex(table.index)
    counts = ["heat_clear_spot_pictures", "lorry_usable_pictures"]
    table[counts] = table[counts].fillna(0).astype(int)
    return table.round(3)


def nowcast(official, satellite, min_months=RULES["compare"]["min_months"]):
    """Guess each month as last month plus b times the satellite change, b from earlier months only.

    Both arguments are monthly series indexed "YYYY-MM". Only months that directly follow another
    month with both values are used. Returns the guesses beside the simple "same as last month".
    """
    both = pd.concat([official.rename("y"), satellite.rename("x")], axis=1).dropna().sort_index()
    both.index = pd.PeriodIndex(both.index, freq="M")
    prev = both.reindex(both.index - 1)
    prev.index = both.index
    change = (both - prev).dropna()
    rows = []
    for i in range(min_months, len(change)):
        past, month = change.iloc[:i], change.index[i]
        power = (past.x**2).sum()
        b = (past.x * past.y).sum() / power if power else 0.0
        rows.append({"month": str(month), "official": both.y[month], "simple": prev.y[month],
                     "satellite": prev.y[month] + b * change.x[month]})
    return pd.DataFrame(rows, columns=["month", "official", "simple", "satellite"])


def monthly(dates, values):
    return values.groupby(pd.to_datetime(dates).dt.strftime("%Y-%m")).mean()


def errors(guesses):
    """Months compared and the mean absolute error of each guess."""
    return (len(guesses), (guesses.official - guesses.simple).abs().mean(),
            (guesses.official - guesses.satellite).abs().mean())


def heat_scores(pictures, stops, dark_in_a_row):
    """One row per spot: published stoppages hit, missed, lost to cloud, and alarms without one."""
    rows = []
    for (site, spot), p in pictures.groupby(["id", "spot"]):
        clear = p[p.clear == 1].sort_values("date")
        mine = [s for s in stops if s["site"] == site and s["spot"] == spot]
        result = heat.score(list(zip(clear.date, clear.hot_pixels)), [(s["from"], s["to"]) for s in mine],
                            dark_in_a_row)
        seen = {(s["from"], s["to"]) for s in mine if s["seen"]}
        rows.append({"id": site, "spot": spot, "pictures": len(p), "clear": len(clear),
                     "hot_share": round(float((clear.hot_pixels > 0).mean()), 2) if len(clear) else np.nan,
                     **{k: [(a, b, (a, b) in seen) for a, b in v] for k, v in result.items()}})
    return rows
