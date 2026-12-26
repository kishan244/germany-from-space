"""python -m gfs update: read new pictures, then write the weekly table. score: the report. site: the page."""
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date

import pandas as pd

from . import evaluate, heat, lorry, official, report, s2td, scenes, site
from .rules import ROOT, RULES

DATA = ROOT / "data"


def load(name):
    path = DATA / name
    return pd.read_csv(path, dtype={"spot": str}) if path.exists() else pd.DataFrame(columns=["date", "id"])


def collect(name, places, rules, box_of, read, workers, end):
    """Append the rows of each new picture day to data/<name>."""
    records = load(name)
    for place in places:
        done = set(records[records.id == place["id"]].date)
        # The whole span every time: pictures are published days late, and a day that failed once
        # may be older than the newest one read.
        days = scenes.search(box_of(place), rules["since"], end, rules["max_scene_cloud"])
        todo = {d: items for d, items in days.items() if d not in done}
        print(f"{place['id']}: {len(todo)} new picture days", flush=True)
        rows, failed = [], []
        with ThreadPoolExecutor(workers) as pool:
            jobs = {pool.submit(read, place, items): d for d, items in todo.items()}
            for n, job in enumerate(as_completed(jobs), 1):
                try:
                    found = job.result()
                except Exception as error:  # left unrecorded, so the next run reads it again
                    failed.append(f"{jobs[job]}: {error}")
                    continue
                found = found if isinstance(found, list) else [found] if found else []
                rows += [{"date": jobs[job], **row} for row in found]
                if n % 50 == 0:
                    print(f"  {n}/{len(todo)}", flush=True)
        if failed:
            print(f"  {len(failed)} days could not be read, first: {failed[0]}", flush=True)
            if len(failed) > len(todo) / 2 and len(failed) > 5:
                raise RuntimeError(f"most pictures of {place['id']} could not be read")
        if rows:
            records = pd.concat([records, pd.DataFrame(rows)], ignore_index=True)
            keys = [k for k in ("id", "spot", "date") if k in records]
            records = records.drop_duplicates(keys, keep="last").sort_values(keys)
            records.to_csv(DATA / name, index=False)


def site_box(site):
    boxes = list(heat.spot_boxes(site).values())
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]


def update(end):
    s2td.forest()  # fetched once, before threads would race for it
    collect("heat_pictures.csv", RULES["steel"], RULES["heat"], site_box, heat.read_site, 12, end)
    collect("lorry_pictures.csv", RULES["road"], RULES["lorry"], lambda r: r["box"], lorry.read_road, 4, end)
    toll = official.toll()
    toll.rename_axis("date").to_csv(DATA / "toll_daily.csv")  # so the page builds without a download
    table = evaluate.weekly_table(load("heat_pictures.csv"), load("lorry_pictures.csv"), toll)
    table.to_csv(DATA / "weekly.csv")
    print(f"data/weekly.csv: {len(table)} weeks, newest {table.index[-1]}")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "update"
    if command == "update":
        update(sys.argv[2] if len(sys.argv) > 2 else str(date.today()))
    elif command == "score":
        report.write(load("heat_pictures.csv"), load("lorry_pictures.csv"), official.toll(),
                     official.crude_steel())
    elif command == "site":
        print(site.build())
    elif command == "pictures":
        site.pictures()
    else:
        sys.exit(__doc__)
