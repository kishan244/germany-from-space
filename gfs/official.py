"""The official figures the satellite numbers are compared with."""
import io
import urllib.request

import openpyxl
import pandas as pd

from .rules import ROOT

TOLL_URL = ("https://www.destatis.de/DE/Themen/Branchen-Unternehmen/Industrie-Verarbeitendes-Gewerbe/"
            "Publikationen/Downloads-Konjunktur/statistischer-bericht-lkw-maut-fahrleistungsindex-"
            "5421901.xlsx?__blob=publicationFile")


def parse_toll(workbook_bytes):
    """Daily unadjusted truck toll mileage index (2021 = 100) from the Destatis report."""
    book = openpyxl.load_workbook(io.BytesIO(workbook_bytes), read_only=True)
    rows = book["42191-b01"].iter_rows(values_only=True)
    days = {r[0].strftime("%Y-%m-%d"): float(r[3]) for r in rows if hasattr(r[0], "strftime")}
    if not days:
        raise ValueError("no daily values in the toll report; has the sheet changed?")
    return pd.Series(days, name="toll_index")


def toll():
    req = urllib.request.Request(TOLL_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return parse_toll(r.read())


def crude_steel():
    """Monthly German production in thousand tonnes, typed from the industry association's releases."""
    return pd.read_csv(ROOT / "data" / "crude_steel_kt.csv").set_index("month")
