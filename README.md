# Germany from Space

A weekly reading of German heavy industry from free Sentinel-2 satellite pictures:

- **Furnace heat** at six steelworks, from the two shortwave infrared bands.
- **Moving lorries** on six motorway stretches. The colour bands are taken a moment apart, so a moving
  vehicle leaves a coloured trail.

Each number is compared with an official figure and with the simplest guess, "the same as last month".

## What it found (pictures up to December 2026)

**Lorries.** All six stretches see far fewer lorries on Sundays (6% to 19% of a workday), and the same
method finds almost nothing on the ground beside the road. Day by day, workday counts follow the truck toll
index with a correlation of 0.76, but only 0.49 once holidays and the days around them are left out.

**Furnace heat.** Of four published stoppages that nobody had looked at before the rules were written:

| stoppage | result | how much it means |
|---|---|---|
| Dillingen furnace 4, 2025 | found | strong: only 5% of other periods this long have an alarm |
| Salzgitter furnace A, 2023 | found | weak: 35% do |
| Bremen furnace 3, 2020 | found | none: 94% do |
| Eisenhüttenstadt, 2022 | not judged | too few clear pictures |

The alarm (three dark clear pictures in a row) also fired 60 times with no published stoppage.

**Against "the same as last month".** The satellite guess is worse on every figure:

| monthly figure | simple guess error | satellite guess error |
|---|---|---|
| truck toll index | 7.09 points | 7.21 points |
| crude steel | 160.8 kt | 166.1 kt |
| oxygen steel | 138.0 kt | 141.5 kt |

So this is a working daily traffic reading and a weak furnace watch, not a forecast of the official figures.
Full tables are in `reports/scores.md`.

**Limits.** Cloud removes 34% to 43% of lorry pictures, and winter months can have none. Crude steel figures
are typed from the steel association's releases and are not updated by the weekly run. A finding is a
coloured trail the model calls a vehicle, so it counts a share of moving lorries, not all of them.

## Run it

Python 3.12. No account or key is needed.

    pip install -r requirements.txt
    python -m gfs update    # read new pictures, write data/weekly.csv
    python -m gfs score     # write reports/scores.md

The first `update` downloads the published lorry model (98 MB). With no records in `data/`, it also reads
years of pictures and takes hours.

A GitHub workflow runs `update` every Monday and saves the table on the branch `update/weekly-data`.
It changes nothing on `main`.

## Files

| file | what it holds |
|---|---|
| `data/weekly.csv` | one row per week; an empty cell means no usable picture |
| `data/heat_pictures.csv`, `data/lorry_pictures.csv` | one row per place and picture |
| `rules.toml`, `RULES.md` | sites, dates and scoring rules, written before looking |
| `reports/scores.md` | hits, misses, cloud gaps, false alarms and the comparisons |
| `THIRD_PARTY.md` | the lorry method and the data sources |

## Tests

    pip install -r requirements-test.txt
    python -m pytest
