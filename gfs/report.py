"""reports/scores.md: hits, misses, cloud gaps, false finds and the comparison with the simple guess."""
import numpy as np
import pandas as pd

from . import evaluate, heat
from .rules import ROOT, RULES

HOLIDAY_TOLL = 100  # index points; workdays below this are holidays and the days around them


def table(header, rows):
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header),
                      *["| " + " | ".join(str(c) for c in r) + " |" for r in rows]]) + "\n"


def spans(items):
    return ", ".join(f"{a} to {b}" + (" (seen before)" if seen else "") for a, b, seen in items) or "-"


def chance(clear_pictures, stops, days, dark_in_a_row):
    """Share of windows `days` long, away from every published stop, that overlap an alarm anyway.

    The yardstick for a hit: near 1 means the alarm would have "found" any period of that length.
    """
    found = heat.alarms(clear_pictures, dark_in_a_row)
    length = pd.Timedelta(days=days)
    windows = [(d, str((pd.Timestamp(d) + length).date())) for d, _ in clear_pictures]
    last = clear_pictures[-1][0] if clear_pictures else ""
    windows = [w for w in windows if w[1] <= last and not any(w[0] <= b and a <= w[1] for a, b in stops)]
    if not windows:
        return None
    return sum(any(w[0] <= b and a <= w[1] for a, b in found) for w in windows) / len(windows)


def stop_chance(pictures, site, spot, start, end):
    """`chance` for one published stop of one spot."""
    p = pictures[(pictures.id == site) & (pictures.spot == spot) & (pictures.clear == 1)].sort_values("date")
    stops = [(x["from"], x["to"]) for x in RULES["stop"] if (x["site"], x["spot"]) == (site, spot)]
    days = (pd.Timestamp(end) - pd.Timestamp(start)).days
    return chance(list(zip(p.date, p.hot_pixels)), stops, days, RULES["heat"]["dark_in_a_row"])


def chance_table(pictures, scores):
    """Every published stop that was hit, beside what chance alone would give."""
    rows = []
    for s in scores:
        for a, b, seen in s["hit"]:
            days = (pd.Timestamp(b) - pd.Timestamp(a)).days
            share = stop_chance(pictures, s["id"], s["spot"], a, b)
            rows.append([s["id"], s["spot"], spans([(a, b, seen)]), days,
                         "-" if share is None else f"{share:.0%}"])
    return table(["site", "spot", "stop that was hit", "days", "other periods this long with an alarm"], rows)


def heat_section(pictures):
    k = RULES["heat"]["dark_in_a_row"]
    scores = evaluate.heat_scores(pictures, RULES["stop"], k)
    out = ["## Heat\n", table(["site", "spot", "pictures", "clear", "hot in clear", "hit", "miss", "cloud gap",
                              "false alarms"],
                             [[s["id"], s["spot"], s["pictures"], s["clear"], s["hot_share"], spans(s["hit"]),
                               spans(s["miss"]), spans(s["cloud_gap"]), len(s["false_alarm"])] for s in scores])]
    out.append("A check added after seeing the results: how often the alarm fires in a period of the same "
               "length with no published stop.\n")
    out.append(chance_table(pictures, scores))
    out.append("Alarm length tried afterwards. Only the length 3 row was fixed in advance; the others show "
               "what another choice would have done and are not a result.\n")
    rows = []
    for n in range(2, 7):
        s = evaluate.heat_scores(pictures, RULES["stop"], n)
        new = lambda key: sum(not seen for r in s for _, _, seen in r[key])
        rows.append([n, new("hit"), new("miss"), new("cloud_gap"), sum(len(r["false_alarm"]) for r in s)])
    out.append(table(["dark in a row", "new stops hit", "missed", "cloud gap", "false alarms"], rows))
    return "\n".join(out)


def sunday_medians(usable, road):
    """The workday and the Sunday pictures of one stretch."""
    q = usable[usable.id == road]
    day = pd.to_datetime(q.date).dt.day_of_week
    return q[day < 5], q[day == 6]


def day_by_day(usable, toll):
    """Workdays with both a satellite value and a toll index, all stretches together."""
    p = usable.assign(toll=usable.date.map(toll))[pd.to_datetime(usable.date).dt.day_of_week < 5]
    return p.groupby("date").agg(value=("value", "mean"), toll=("toll", "first"),
                                 stretches=("id", "size")).dropna()


def correlation(days):
    return np.corrcoef(days.value, days.toll)[0, 1]


def lorry_section(pictures, toll):
    p = evaluate.usable_lorry(pictures)
    p["toll"] = p.date.map(toll)
    rows = []
    for road in RULES["road"]:
        everything = pictures[pictures.id == road["id"]]
        q = p[p.id == road["id"]]
        work, sunday = sunday_medians(p, road["id"])
        both = work.dropna(subset=["toll", "finds"])
        ratio = sunday.finds.median() / work.finds.median()
        rows.append([road["id"], "yes" if road["seen"] else "no", len(everything),
                     f"{len(everything) - len(q)} ({1 - len(q) / len(everything):.0%})", len(work), len(sunday),
                     f"{work.finds.median():.0f}", f"{sunday.finds.median():.0f}",
                     f"{ratio:.2f} " + ("pass" if ratio < RULES["lorry"]["sunday_below"] else "fail"),
                     f"{work.control.median():.0f}",
                     f"{np.corrcoef(both.finds, both.toll)[0, 1]:.2f}"])
    out = ["## Lorries\n", table(["stretch", "seen before", "pictures", "lost to cloud", "workdays", "Sundays",
                                 "middle workday finds", "middle Sunday finds", "Sunday test",
                                 "false finds beside road", "same-day correlation, workdays"], rows)]
    days = day_by_day(p, toll)
    for least in (1, 3):
        d = days[days.stretches >= least]
        out.append(f"All stretches together, workdays with at least {least} usable: {len(d)} days, "
                   f"correlation with the toll index {correlation(d):.2f}.\n")
    d = days[days.toll >= HOLIDAY_TOLL]
    out.append("A check added after seeing the results, because holidays have little traffic in both series: "
               f"on the {len(d)} workdays with a toll index of {HOLIDAY_TOLL} or more the correlation is "
               f"{correlation(d):.2f}.\n")
    return "\n".join(out)


def versus(name, unit, guesses):
    if guesses.empty:
        return [name, "-", "-", "-", "not enough months"]
    n, simple, sat = evaluate.errors(guesses)
    return [name, f"{n} ({guesses.month.iloc[0]} to {guesses.month.iloc[-1]})", f"{simple:.2f} {unit}",
            f"{sat:.2f} {unit}", "satellite" if sat < simple else "simple"]


def monthly_guesses(heat_pictures, lorry_pictures, toll, steel):
    """The two guesses for each official figure, by the name scores.md gives it."""
    h = evaluate.usable_heat(heat_pictures)
    lo = evaluate.usable_lorry(lorry_pictures)
    work = lo[pd.to_datetime(lo.date).dt.day_of_week < 5]
    last_full = str(pd.Period(toll.index.max(), "M") - 1)
    toll_month = evaluate.monthly(toll.index.to_series(), toll)[:last_full]
    heat_month = evaluate.monthly(h.date, h.hot)
    pairs = {"truck toll index": ("points", toll_month, evaluate.monthly(lo.date, lo.value)),
             "truck toll index, workday pictures only (added after)":
                 ("points", toll_month, evaluate.monthly(work.date, work.value)),
             "crude steel, all": ("kt", steel.crude_kt, heat_month),
             "oxygen steel (blast furnace route)": ("kt", steel.oxygen_kt, heat_month)}
    return {name: (unit, evaluate.nowcast(official, satellite))
            for name, (unit, official, satellite) in pairs.items()}


def monthly_section(heat_pictures, lorry_pictures, toll, steel):
    rows = [versus(name, unit, guesses) for name, (unit, guesses)
            in monthly_guesses(heat_pictures, lorry_pictures, toll, steel).items()]
    return "## Against the official figures, by month\n\n" + table(
        ["figure", "months compared", "simple guess error", "satellite guess error", "closer"], rows)


def write(heat_pictures, lorry_pictures, toll, steel):
    text = "\n".join([
        "# Scores\n",
        f"Made by `python -m gfs score` from pictures up to {max(heat_pictures.date.max(), lorry_pictures.date.max())}. "
        "Errors are mean absolute errors. The rules are in `RULES.md`.\n",
        heat_section(heat_pictures), lorry_section(lorry_pictures, toll),
        monthly_section(heat_pictures, lorry_pictures, toll, steel)])
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "scores.md").write_text(text)
    print(text)
