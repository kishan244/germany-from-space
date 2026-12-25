"""Intent (the task's method): count moving lorries as Fisser and others 2022 (S2TD) do.

The fixture is a real crop of the A 2 near Oelde on 2026-11-24; 17 is what the authors' own code
counts on it. The first run downloads their 98 MB model.
"""
from pathlib import Path

import numpy as np

from gfs import lorry, s2td


def test_counts_what_the_authors_code_counts():
    crop = np.load(Path(__file__).parent / "fixtures" / "a2_2026-11-24.npz")
    red, green, blue, nir = crop["bands"].astype(np.float32)
    assert lorry.count(red, green, blue, nir, crop["road"], s2td.forest()) == 17
