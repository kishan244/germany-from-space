"""reports/scores.md: hits, misses, cloud gaps, false finds and the comparison with the simple guess."""
import numpy as np
import pandas as pd

from . import evaluate
from .rules import ROOT, RULES


def table(header, rows):
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header),
                      *["| " + " | ".join(str(c) for c in r) + " |" for r in rows]]) + "\n"


def spans(items):
    return ", ".join(f"{a} to {b}" + (" (seen before)" if seen else "") for a, b, seen in items) or "-"


def heat_section(pictures):
    k = RULES["heat"]["dark_in_a_row"]
    scores = evaluate.heat_scores(pictures, RULES["stop"], k)
    out = ["## Heat\n", table(["site", "spot", "pictures", "clear", "hot in clear", "hit", "miss", "cloud gap",
                              "false alarms"],
                             [[s["id"], s["spot"], s["pictures"], s["clear"], s["hot_share"], spans(s["hit"]),
                               spans(s["miss"]), spans(s["cloud_gap"]), len(s["false_alarm"])] for s in scores])]
    out.append("Alarm length tried afterwards. Only the length 3 row was fixed in advance; the others show "
               "what another choice would have done and are not a result.\n")
    rows = []
    for n in range(2, 7):
        s = evaluate.heat_scores(pictures, RULES["stop"], n)
        new = lambda key: sum(not seen for r in s for _, _, seen in r[key])
        rows.append([n, new("hit"), new("miss"), new("cloud_gap"), sum(len(r["false_alarm"]) for r in s)])
    out.append(table(["dark in a row", "new stops hit", "missed", "cloud gap", "false alarms"], rows))
    return "\n".join(out)


def lorry_section(pictures, toll):
    p = evaluate.usable_lorry(pictures)
    p["day"] = pd.to_datetime(p.date).dt.dayofweek
    p["toll"] = p.date.map(toll)
    rows = []
    for road in RULES["road"]:
        everything = pictures[pictures.id == road["id"]]
        q = p[p.id == road["id"]]
        work, sunday = q[q.day < 5], q[q.day == 6]
        both = work.dropna(subset=["toll", "finds"])
        ratio = sunday.finds.median() / work.finds.median()
        rows.append([road["id"], "yes" if road["seen"] else "no", len(everything),
                     f"{len(everything) - len(q)} ({1 - len(q) / len(everything):.0%})", len(work), len(sunday),
                     f"{work.finds.median():.0f}", f"{sunday.finds.median():.0f}",
                     f"{ratio:.2f} " + ("pass" if ratio < 0.6 else "fail"),
                     f"{work.control.median():.0f}",
                     f"{np.corrcoef(both.finds, both.toll)[0, 1]:.2f}"])
    out = ["## Lorries\n", table(["stretch", "seen before", "pictures", "lost to cloud", "workdays", "Sundays",
                                 "middle workday finds", "middle Sunday finds", "Sunday test",
                                 "false finds beside road", "same-day correlation, workdays"], rows)]
    days = p[p.day < 5].groupby("date").agg(value=("value", "mean"), toll=("toll", "first"),
                                            stretches=("id", "size")).dropna()
    for least in (1, 3):
        d = days[days.stretches >= least]
        out.append(f"All stretches together, workdays with at least {least} usable: {len(d)} days, "
                   f"correlation with the toll index {np.corrcoef(d.value, d.toll)[0, 1]:.2f}.\n")
    return "\n".join(out)


def versus(name, unit, official, satellite):
    guesses = evaluate.nowcast(official, satellite)
    if guesses.empty:
        return [name, "-", "-", "-", "not enough months"]
    n, simple, sat = evaluate.errors(guesses)
    return [name, f"{n} ({guesses.month.iloc[0]} to {guesses.month.iloc[-1]})", f"{simple:.2f} {unit}",
            f"{sat:.2f} {unit}", "satellite" if sat < simple else "simple"]


def monthly_section(heat_pictures, lorry_pictures, toll, steel):
    h = evaluate.usable_heat(heat_pictures)
    lo = evaluate.usable_lorry(lorry_pictures)
    lo = lo[~lo.date.isin(evaluate.sunday_dates(lo.date))]
    toll_month = evaluate.monthly(toll.index.to_series(), toll)
    last_full = str(pd.Period(toll.index.max(), "M") - 1)
    heat_month = evaluate.monthly(h.date, h.hot)
    rows = [versus("truck toll index", "points", toll_month[:last_full], evaluate.monthly(lo.date, lo.value)),
            versus("crude steel, all", "kt", steel.crude_kt, heat_month),
            versus("oxygen steel (blast furnace route)", "kt", steel.oxygen_kt, heat_month)]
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
