# Germany from Space

![The A 2 motorway near Oelde on a Tuesday, with moving vehicles as coloured dots, and on a Sunday, nearly empty](docs/sunday.png)

**Finding** (pictures up to December 2026): free Sentinel-2 pictures see the Sunday driving ban. On all six motorway stretches watched,
a middle Sunday shows 6% to 18% of the lorries of a middle workday. The picture is the A 2 near Oelde on
Tuesday 13 May and Sunday 11 May 2025.

The page built from this repository reads German blast furnaces and motorway lorries once a week, and
compares both with official figures. Full results are in [`reports/scores.md`](reports/scores.md).

## Run it

Python 3.12. No account or key is needed.

    pip install -r requirements.txt
    python -m gfs site       # build the page into site/ from the data in this repository
    python -m http.server -d site

    python -m gfs update     # read new pictures, write data/weekly.csv
    python -m gfs score      # write reports/scores.md
    python -m gfs pictures   # cut the pictures on the page again

    pip install -r requirements-test.txt
    python -m pytest

The first `update` downloads the published lorry model (98 MB). With no records in `data/`, it also reads
years of pictures and takes hours. A GitHub workflow runs `update` every Monday and saves the table on the
branch `update/weekly-data`.

## Limits

- **No forecast.** The satellite guess is no real improvement on "the same as last month": 6.91 against
  7.01 points for the truck toll index, 166 against 161 thousand tonnes for crude steel.
- **The furnace watch is weak.** Of four published stoppages nobody had looked at, one hit means something
  (Dillingen), one is weak, one proves nothing and one was hidden by cloud. The alarm also fired 60 times
  with no published stoppage.
- **Cloud.** A third or more of the road pictures are lost to it, and whole weeks in winter can have none.
  A week whose only clear picture is from a weekend looks low.
- Day by day, workday lorry counts follow the toll index with a correlation of 0.76, but only 0.49 on days
  with an index of 100 or more, which leaves out holidays and the days around them.
- Crude steel figures are typed from the steel association's releases; the weekly run does not update them.
- A find is a coloured trail the model calls a vehicle: a share of the moving lorries, not all of them.

The sites, dates and scoring rules were written before looking: [`RULES.md`](RULES.md).
Contains modified Copernicus Sentinel data. Other sources and licences: [`THIRD_PARTY.md`](THIRD_PARTY.md).
