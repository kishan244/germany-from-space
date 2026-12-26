"""python -m gfs site: the static page, built from data/ alone. python -m gfs pictures: the satellite cut-outs."""
import datetime as dt
import shutil
from html import escape

import pandas as pd

from . import evaluate, report
from .rules import ROOT, RULES

WEB = ROOT / "web"
MIN_ROAD_PICTURES = 3   # fewer than this and a week's lorry number is one road on one day
MIN_MONTH_ROADS = 5     # pictures a month needs to be drawn
MIN_MONTH_LOOKS = 10    # clear furnace looks a month needs to be drawn
FOUND_BELOW = 0.10      # share of other periods with an alarm under which a hit says something
WEAK_BELOW = 0.50       # above this the alarm fires too often for a hit to say anything

PLACES = {"dillingen": "Dillingen", "salzgitter": "Salzgitter", "bremen": "Bremen",
          "eisenhuettenstadt": "Eisenhüttenstadt", "duisburg_tk": "Duisburg", "duisburg_hkm": "Duisburg"}
ROADS = {r["id"]: f"{r['ref']} near {r['id'].split('_', 1)[1].title()}" for r in RULES["road"]}
# The days on the page. The captions below describe what these pictures show: change them together.
SHOTS = {"before": "2025-05-18", "after": "2025-08-08", "work": "2025-05-13", "sunday": "2025-05-11"}
CREDIT = ("Contains modified Copernicus Sentinel data 2019–{year}. Motorways © OpenStreetMap contributors. "
          "Truck toll index: Statistisches Bundesamt (Destatis), dl-de/by-2-0. "
          "Crude steel: Wirtschaftsvereinigung Stahl.")


def day(text):
    d = dt.date.fromisoformat(text)
    return f"{d.day} {d:%B} {d.year}"


def this_week(weekly):
    """The newest week with enough road pictures, and the day since which nothing could be read.

    `weekly` is data/weekly.csv. Either part is None when there is no such week.
    """
    enough = weekly[(weekly.lorry_usable_pictures >= MIN_ROAD_PICTURES) & weekly.lorry_all.notna()]
    read = weekly[(weekly.lorry_usable_pictures > 0) | (weekly.heat_clear_spot_pictures > 0)]
    gap = None
    if read.empty:
        gap = weekly.week.iloc[0]
    elif read.week.iloc[-1] < weekly.week.iloc[-1]:
        gap = str(dt.date.fromisoformat(read.week.iloc[-1]) + dt.timedelta(7))
    if enough.empty:
        return None, gap
    w = enough.iloc[-1]
    looks = int(w.heat_clear_spot_pictures)
    return {"week": w.week, "lorries": round(w.lorry_all * 100), "looks": looks,
            "hot": round(w.heat_all * looks) if looks else 0,
            "roads": int(sum(pd.notna(w[f"lorry_{road}"]) for road in ROADS))}, gap


def months(dates, values, least=1):
    """Monthly means; a month with fewer than `least` values is left out, so the line breaks there."""
    g = pd.Series(list(values)).groupby(pd.to_datetime(pd.Series(list(dates))).dt.strftime("%Y-%m"))
    return g.mean()[g.size() >= least]


def month_span(first, last):
    return pd.period_range(first, last, freq="M").astype(str)


def full_months(daily):
    """Monthly means of a daily series; a month that is not over yet, or has holes, is left out."""
    month = pd.to_datetime(daily.index).to_period("M")
    g = daily.groupby(month)
    mean = g.mean()[g.size() == g.size().index.days_in_month]
    mean.index = mean.index.astype(str)
    return mean


def chart(series, lo, hi, ticks, width, height, label, unit=""):
    """A line chart over months. `series` is [(values, colour, name)], all indexed by the same "YYYY-MM".

    The axis grows past `lo` and `hi` in steps of the ticks, so a reading is never drawn somewhere else.
    """
    index = series[0][0].index
    step, ticks = ticks[1] - ticks[0], list(ticks)
    for values, _, _ in series:
        while values.max() > hi:
            hi += step
            ticks.append(hi)
        while values.min() < lo:
            lo -= step
            ticks.insert(0, lo)
    left, right, top, bottom = 42, 8, 8, 22
    x = lambda i: left + i * (width - left - right) / max(len(index) - 1, 1)
    y = lambda v: top + (hi - v) * (height - top - bottom) / (hi - lo)
    out = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="{escape(label)}">']
    for t in ticks:
        out.append(f'<path d="M{left} {y(t):.1f}H{width - right}" stroke="currentColor" stroke-opacity=".14"/>'
                   f'<text x="{left - 6}" y="{y(t) + 4:.1f}" text-anchor="end" class="ax">{t:,}{unit}</text>')
    out += [f'<text x="{x(i):.1f}" y="{height - 5}" class="ax">{m[:4]}</text>'
            for i, m in enumerate(index) if m.endswith("-01")]
    for values, colour, _ in series:
        path, pen = "", "M"
        for i, v in enumerate(values):
            if pd.isna(v):
                pen = "M"
                continue
            path += f"{pen}{x(i):.1f} {y(v):.1f}"
            pen = "L"
            out.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="2" fill="{colour}"/>')
        out.append(f'<path d="{path}" fill="none" stroke="{colour}" stroke-width="2"/>')
    return "".join(out) + "</svg>"


def both(draw):
    """The same drawing again at phone width, so its labels stay readable there."""
    return f'<div class="wide">{draw(False)}</div><div class="slim">{draw(True)}</div>'


def lines(series, lo, hi, ticks, height, label, unit=""):
    drawn = both(lambda slim: chart(series, lo, hi, ticks, 360 if slim else 720, height, label, unit))
    return drawn + "".join(f'<p class="cap">{name}: not enough data.</p>'
                           for values, _, name in series if values.isna().all())


def week_grid(weekly, slim):
    """One square per week: a year a row, or two half rows on a phone."""
    per_row, step = (27, 11.6) if slim else (53, 13)
    cells, row, year, rows_in_year = [], 0, None, 1
    for w in weekly.itertuples():
        y, number, _ = dt.date.fromisoformat(w.week).isocalendar()
        if y != year:
            row += rows_in_year if year else 0
            year, rows_in_year = y, -(-53 // per_row)
            cells.append(f'<text x="0" y="{row * 17 + 11}" class="ax">{y}</text>')
        line, column = divmod(number - 1, per_row)
        looks = int(w.heat_clear_spot_pictures)
        if not looks:
            colour, what = "c0", "no clear picture"
        else:
            colour = "c3" if w.heat_all >= 0.75 else "c2" if w.heat_all >= 0.4 else "c1"
            what = f"{round(w.heat_all * looks)} of {looks} looks hot"
        cells.append(f'<rect class="{colour}" x="{36 + column * step:.1f}" y="{(row + line) * 17 + 1}" '
                     f'width="{step - 2:.1f}" height="14" rx="1.5"><title>{day(w.week)}: {what}</title></rect>')
    return (f'<svg viewBox="0 0 {36 + per_row * step:.0f} {(row + rows_in_year) * 17}" width="100%" role="img" '
            f'aria-label="Every week, coloured by how many furnace looks showed heat">{"".join(cells)}</svg>')


def verdict(share):
    """What a hit is worth, given how often the alarm also fires when nothing was published."""
    if share is None or share >= WEAK_BELOW:
        return "Proves nothing"
    return "Found" if share < FOUND_BELOW else "Found, weakly"


def stop_cards(pictures):
    """One card for each stoppage nobody had looked at before the rules, and one for every miss.

    Also returns the false alarms of all spots together.
    """
    scores = evaluate.heat_scores(pictures, RULES["stop"], RULES["heat"]["dark_in_a_row"])
    cards = []
    for stop in sorted(RULES["stop"], key=lambda s: s["from"], reverse=True):
        score = next((r for r in scores if (r["id"], r["spot"]) == (stop["site"], stop["spot"])),
                     {"hit": [], "miss": []})  # a spot without a single picture is "Not seen"
        span = (stop["from"], stop["to"], stop["seen"])
        missed = span in score["miss"]
        if stop["seen"] and not missed:
            continue
        if span in score["hit"]:
            share = report.stop_chance(pictures, stop["site"], stop["spot"], stop["from"], stop["to"])
            result = verdict(share)
            why = ("No other period to compare with." if share is None else
                   f"{share * 100:.0f} in 100 other periods this long also raise the alarm.")
        elif missed:
            result, why = "Missed", "Clear pictures, but no alarm."
            if stop["spot"] == "site":
                why += " The works is watched as one square, so a second furnace keeps it hot."
            if stop["seen"]:
                why += " Looked at before the rules were written."
        else:
            result, why = "Not seen", "Too few clear pictures."
        furnace = "" if stop["spot"] == "site" else f", furnace {stop['spot']}"
        start, end = dt.date.fromisoformat(stop["from"]), dt.date.fromisoformat(stop["to"])
        cards.append(f'<div class="card"><b>{result}</b><p>{PLACES[stop["site"]]}{furnace}<br>'
                     f'<span>{start:%B %Y} to {end:%B %Y}</span></p><small>{why}</small></div>')
    return "".join(cards), sum(len(r["false_alarm"]) for r in scores)


def middle(finds):
    """A median of whole counts is whole or a half."""
    return "not enough data" if finds.empty else f"{finds.median():g}"


def sunday_rows(lorry):
    usable = lorry[lorry.usable == 1]
    rows = []
    for road, name in ROADS.items():
        work, sunday = report.sunday_medians(usable, road)
        rows.append(f'<tr><th>{name}</th><td class="n">{middle(work.finds)}</td>'
                    f'<td class="n">{middle(sunday.finds)}</td></tr>')
    return "".join(rows)


def forecast(heat, lorry, toll, steel):
    """Both satellite guesses beside "same as last month", weak or not."""
    guesses = report.monthly_guesses(heat, lorry, toll, steel)
    parts = []
    for name, text in (("truck toll index", "on the truck toll index the satellite guess is off by {sat:.2f} "
                                            "points and the simple one by {simple:.2f}"),
                       ("crude steel, all", "on crude steel by {sat:.0f} thousand tonnes against {simple:.0f}")):
        months_compared, simple, sat = evaluate.errors(guesses[name][1])
        parts.append(text.format(sat=sat, simple=simple) if months_compared
                     else f"not enough data for {name}")
    return f"As a forecast, against “same as last month”: {'; '.join(parts)}."


def day_note(lorry, toll):
    """How far single days agree with the official index, with and without holidays."""
    days = report.day_by_day(evaluate.usable_lorry(lorry), toll).dropna()
    working = days[days.toll >= report.HOLIDAY_TOLL]
    # no correlation exists for fewer than two days, or when one side never changes
    every, work = (f"{report.correlation(d):.2f}" if min(d.value.nunique(), d.toll.nunique()) > 1 else None
                   for d in (days, working))
    leaves_out = (f"on days with an index of {report.HOLIDAY_TOLL} or more, which leaves out holidays "
                  "and the days around them")
    if every and work:
        return (f"Day by day, workday counts follow the official index with a correlation of {every}, "
                f"and of only {work} {leaves_out}.")
    return (f"Day by day, correlation of workday counts with the official index: {every or 'not enough data'}; "
            f"{leaves_out}: {work or 'not enough data'}.")


def page(data):
    """The whole page as one string, from the files in `data`."""
    weekly = pd.read_csv(data / "weekly.csv")
    heat = pd.read_csv(data / "heat_pictures.csv", dtype={"spot": str})
    lorry = pd.read_csv(data / "lorry_pictures.csv")
    toll = pd.read_csv(data / "toll_daily.csv", index_col="date").toll_index
    steel = pd.read_csv(data / "crude_steel_kt.csv").set_index("month")

    head, gap = this_week(weekly)
    if head:
        furnaces = (f'<b>{head["hot"]}/{head["looks"]}</b><p>clear furnace looks hot, same week</p>'
                    if head["looks"] else "<b>—</b><p>no clear furnace look that week</p>")
        numbers = (f'<div><b>{head["lorries"]}</b><p>lorries per 100 on a {RULES["lorry"]["base_year"]} workday, week of '
                   f'{day(head["week"])}, from {head["roads"]} of {len(ROADS)} motorway stretches</p></div>'
                   f"<div>{furnaces}</div>")
    else:
        numbers = "<div><b>—</b><p>no week with enough road pictures yet</p></div>"
    numbers += (f"<div><b>—</b><p>since {day(gap)}: no clear picture</p></div>" if gap else
                f'<div><b>{day(weekly.week.iloc[-1])[:-5]}</b><p>newest week with a clear picture</p></div>')

    base = str(RULES["lorry"]["base_year"])
    sat = evaluate.usable_lorry(lorry)
    sat = months(sat.date, sat.value, MIN_MONTH_ROADS)
    off = full_months(toll)
    sat, off = 100 * sat / sat[sat.index.str[:4] == base].mean(), 100 * off / off[off.index.str[:4] == base].mean()
    # from the base year's January, whatever cloud or a missing series leaves out
    road_span = month_span(f"{base}-01", max([f"{base}-01", *off.index, *sat.index]))
    sat, off = sat.reindex(road_span), off.reindex(road_span)
    looks = evaluate.usable_heat(heat)
    share = 100 * months(looks.date, looks.hot, MIN_MONTH_LOOKS)
    # one span for the furnace and the steel chart, so they line up while the typed steel figures lag
    first = min(steel.index if len(steel) else share.index, default=f"{base}-01")
    span = month_span(first, max([first, *steel.index, *share.index]))
    share, crude = share.reindex(span), steel.crude_kt.reindex(span)

    newest = (f"; the newest month here is {dt.date.fromisoformat(steel.index.max() + '-01'):%B %Y}"
              if len(steel) else "")
    cards, false_alarms = stop_cards(heat)
    years = dt.date.fromisoformat(weekly.week.iloc[-1]).year
    empty = int((weekly.heat_clear_spot_pictures == 0).sum())
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="German blast furnaces and motorway lorries, read every week from free satellite pictures.">
<title>Germany from space</title>
<style>{(WEB / "page.css").read_text()}</style>
<body>
<main>
<h1>German industry, one week at a time, when the clouds allow it.</h1>
<p class="sub">Each square is a week. Colour shows how often blast furnaces gave off heat in clear satellite pictures. {empty} of {len(weekly)} weeks had no clear look at all.</p>
<div class="sheet">{both(lambda slim: week_grid(weekly, slim))}
<div class="legend"><span><i class="c3"></i>most looks hot</span><span><i class="c2"></i>some hot</span><span><i class="c1"></i>mostly dark</span><span><i class="c0"></i>no clear picture</span></div></div>
<div class="now">{numbers}</div>

<div class="split">
<figure>
<div class="cmp" style="--p:65%">
<img src="img/after.png" width="120" height="120" alt="Infrared picture of Dillingen on {day(SHOTS["after"])}: the upper furnace glows, the lower one is dark">
<img class="top" src="img/before.png" width="120" height="120" alt="Infrared picture of Dillingen on {day(SHOTS["before"])}: the lower furnace glows">
<div class="top"><span class="l">{day(SHOTS["before"])}</span></div><div class="rest"><span class="r">{day(SHOTS["after"])}</span></div><i></i>
<input type="range" min="0" max="100" value="65" aria-label="Slide between the two days" oninput="this.parentNode.style.setProperty('--p',this.value+'%')">
</div>
<figcaption class="cap">Dillingen in infrared. Slide between the two days.</figcaption>
</figure>
<div><h2>A furnace goes dark</h2><p>The lower furnace was repaired from May to August 2025. Its glow disappears; the furnace above keeps burning.</p></div>
</div>

<h2>The Sunday test</h2>
<p class="sub">Lorries mostly may not drive on Sundays, so a count of real lorries has to drop. Each rainbow dot is something moving.</p>
<div class="split">
<div class="two">
<figure><img src="img/work.png" width="120" height="120" alt="Motorway on a working day with moving vehicles as coloured dots"><figcaption class="cap">A 2 near Oelde, {day(SHOTS["work"])}</figcaption></figure>
<figure><img src="img/sunday.png" width="120" height="120" alt="The same stretch on a Sunday, nearly empty"><figcaption class="cap">Sunday, {day(SHOTS["sunday"])}</figcaption></figure>
</div>
<table><tr><th>Middle number of finds</th><th class="n">Workday</th><th class="n">Sunday</th></tr>{sunday_rows(lorry)}</table>
</div>

<h2>Lorries: satellite against the official toll index</h2>
<p class="cap"><b style="color:#c2410c">Orange: satellite.</b> Grey: official. {base} = 100. Months with fewer than {MIN_MONTH_ROADS} road pictures are left out.</p>
{lines([(off, "#52606d", "Official index"), (sat, "#c2410c", "Satellite")], 0, 200, [0, 50, 100, 150, 200], 240, "Monthly lorry traffic, satellite against official")}
<p class="cap">{day_note(lorry, toll)} A week whose only clear picture is from a weekend looks low.</p>
<h2>Furnace looks showing heat</h2>
{lines([(share, "#c2410c", "Furnace looks")], 0, 100, [0, 50, 100], 140, "Share of clear furnace looks showing heat, by month", "%")}
<h2>German crude steel, thousand tonnes a month (official)</h2>
{lines([(crude, "#52606d", "Crude steel")], 1500, 4000, [2000, 3000, 4000], 140, "German crude steel by month")}
<p class="cap">Typed from the steel association's releases{newest}.</p>

<h2>Hits and misses</h2>
<p class="sub">Published stoppages that nobody had looked at before the rules were written, and every miss.</p>
<div class="cards">{cards}</div>
<p class="also">The alarm also fired {false_alarms} times with no published stoppage. {forecast(heat, lorry, toll, steel)}</p>
<footer>{CREDIT.format(year=years)}</footer>
</main>
</body>
</html>
"""


def build(data=ROOT / "data", out=ROOT / "site"):
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(WEB / "img", out / "img", dirs_exist_ok=True)
    (out / "index.html").write_text(page(data), encoding="utf-8")
    return out / "index.html"


def pictures():
    """Cut the four pictures out of the public Sentinel-2 files into web/img, one pixel per pixel."""
    import numpy as np
    from PIL import Image
    from rasterio.warp import transform

    from . import lorry, scenes

    def scene(box, when):
        item = scenes.search(box, when, when, 100)[when][0]
        return item, scenes.grid(item, box)

    def square(x, y, half=600):
        return (x - half, y - half, x + half, y + half)

    def save(name, bands):
        rgb = np.clip(np.nan_to_num(np.dstack(bands)), 0, 1)
        Image.fromarray((rgb * 255).astype(np.uint8)).save(WEB / "img" / f"{name}.png", optimize=True)

    (WEB / "img").mkdir(parents=True, exist_ok=True)
    lat, lon = 49.3507, 6.7368  # between the two Dillingen furnaces
    for name in ("before", "after"):
        item, (crs, _) = scene([lon - 0.02, lat - 0.015, lon + 0.02, lat + 0.015], SHOTS[name])
        (x,), (y,) = transform("EPSG:4326", crs, [lon], [lat])
        bounds = square(round(x / 20) * 20, round(y / 20) * 20)
        swir2, swir1, grey = (scenes.reflectance(item, band, bounds, crs, 10) / 10000
                              for band in ("swir22", "swir16", "red"))
        heat = np.clip((swir2 - swir1) / 0.25, 0, 1)  # only what glows gets colour
        base = np.clip(grey * 2.6, 0, 0.75)
        save(name, [base * (1 - heat) + heat, base * (1 - heat) + np.clip(swir1, 0, 1) * 0.8 * heat,
                    base * (1 - heat)])
    road = next(r for r in RULES["road"] if r["id"] == "a2_oelde")
    centre = None
    for name in ("work", "sunday"):
        item, (crs, around) = scene(road["box"], SHOTS[name])
        if centre is None:  # a spot on the road in the middle of the stretch, kept for both days
            rows, cols = np.nonzero(lorry.road_mask(road["id"], crs, around))
            k = np.argsort(cols)[len(cols) // 2]
            centre = (round((around[0] + cols[k] * 10) / 10) * 10, round((around[3] - rows[k] * 10) / 10) * 10)
        save(name, [scenes.reflectance(item, band, square(*centre), crs, 10) / 10000 * 4
                    for band in ("red", "green", "blue")])
    pair = Image.new("RGB", (970, 480), "white")
    for i, name in enumerate(("work", "sunday")):
        pair.paste(Image.open(WEB / "img" / f"{name}.png").resize((480, 480), Image.NEAREST), (i * 490, 0))
    (ROOT / "docs").mkdir(exist_ok=True)
    pair.save(ROOT / "docs" / "sunday.png", optimize=True)
