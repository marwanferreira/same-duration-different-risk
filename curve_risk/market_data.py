"""Read the ECB's original SDMX CSV observations and preserve session order."""

import csv
import gzip
from collections import defaultdict
from datetime import date
from math import isfinite
from pathlib import Path

from .risk import SpotCurve

DATA = Path(__file__).with_name("data")
HISTORY = DATA / "ecb_aaa_history.csv.gz"
RECENT_CURVES = DATA / "ecb_aaa_2026.csv.gz"
TENORS = tuple(range(1, 11))


def load_curves(path: Path) -> dict[date, SpotCurve]:
    open_source = gzip.open if path.suffix == ".gz" else open
    observations: dict[date, dict[int, float]] = defaultdict(dict)
    with open_source(path, "rt", newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            session = date.fromisoformat(row["TIME_PERIOD"])
            tenor = int(row["DATA_TYPE_FM"][3:-1])
            rate = float(row["OBS_VALUE"]) / 100
            if tenor in observations[session] or not isfinite(rate):
                raise ValueError(f"Duplicate or invalid rate on {session}, tenor {tenor}Y.")
            observations[session][tenor] = rate

    curves = {}
    for session, rates in sorted(observations.items()):
        if sorted(rates) != list(TENORS):
            raise ValueError(f"Expected 1Y–10Y ECB spot rates for {session}.")
        curves[session] = SpotCurve(tuple(rates[tenor] for tenor in TENORS))
    if not curves:
        raise ValueError(f"No observations in {path}.")
    return curves
