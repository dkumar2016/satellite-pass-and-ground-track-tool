"""TLEs: fetch from CelesTrak, decode by hand, propagate with SGP4.

    build_url(norad_id)      -> CelesTrak GP query URL and parameters
    fetch_tle(norad_id)      -> name, line1, line2 (cached; re-fetched after 2 h)
    tle_checksum(line)       -> expected checksum digit for one TLE line
    decode_tle(line1, line2) -> validated: epoch, i, RAAN, e, argp, M, n, BSTAR
    sgp4_states(tle, times)  -> TEME position and velocity at each time
"""

import time
from pathlib import Path

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import requests

import numpy as np
from sgp4.api import Satrec, jday

CELESTRAK_GP_URL = "https://celestrak.org/NORAD/elements/gp.php"

CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
CACHE_MAX_AGE_S = 2 * 3600



def build_url(norad_id: int) -> tuple[str, dict]:
    """Return the CelesTrak GP query URL and parameters for one satellite."""
    if not isinstance(norad_id, int) or norad_id <= 0:
        raise ValueError(f"norad_id must be a positive integer, got {norad_id!r}")
    params = {"CATNR": norad_id, "FORMAT": "TLE"}
    return CELESTRAK_GP_URL, params


def _split_tle_text(text: str) -> tuple[str, str, str]:
    """Turn raw CelesTrak text into (name, line1, line2), or raise ValueError."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) != 3 or not lines[1].startswith("1 ") or not lines[2].startswith("2 "):
        raise ValueError(f"Not a 3-line TLE: {text[:80]!r}")
    return lines[0], lines[1], lines[2]


def fetch_tle(norad_id: int, max_age_s: float = CACHE_MAX_AGE_S) -> tuple[str, str, str]:
    """Return (name, line1, line2): from the cache if fresh, else from CelesTrak."""
    url, params = build_url(norad_id)
    cache_file = CACHE_DIR / f"catnr_{norad_id}.tle"

    if cache_file.exists() and time.time() - cache_file.stat().st_mtime < max_age_s:
        text = cache_file.read_text()
        print(f"NORAD {norad_id}: from cache")
    else:
        response = requests.get(url, params=params, timeout=10)
        if response.status_code != 200:
            raise RuntimeError(
                f"CelesTrak returned HTTP {response.status_code} for NORAD {norad_id}; not retrying"
            )
        text = response.text
        _split_tle_text(text)              # raises if it isn't a real TLE, so bad data is never cached
        CACHE_DIR.mkdir(exist_ok=True)
        cache_file.write_text(text)
        print(f"NORAD {norad_id}: downloaded")

    return _split_tle_text(text)


def tle_checksum(line: str) -> int:
    """Return the expected checksum digit for one TLE line (computed from its first 68 characters)."""
    total = 0
    for ch in line[:68]:
        if ch.isdigit():
            total += int(ch)
        elif ch == "-":
            total += 1
    return total % 10


@dataclass
class DecodedTLE:
    norad_id: int
    epoch_utc: datetime
    inclination_deg: float
    raan_deg: float
    eccentricity: float
    arg_perigee_deg: float
    mean_anomaly_deg: float
    mean_motion_rev_per_day: float
    bstar_per_earth_radii: float


def decode_tle(line1: str, line2: str) -> DecodedTLE:
    """Validate a TLE and decode its fields by hand."""
    # --- validation ---
    for n, line in ((1, line1), (2, line2)):
        if len(line) != 69:
            raise ValueError(f"Line {n} is {len(line)} characters, expected 69")
        if not line.startswith(f"{n} "):
            raise ValueError(f"Line {n} should start with '{n} '")
        if tle_checksum(line) != int(line[68]):
            raise ValueError(f"Line {n} checksum failed")
    if line1[2:7] != line2[2:7]:
        raise ValueError("NORAD IDs on line 1 and line 2 don't match")

    # --- epoch ---
    yy = int(line1[18:20])
    year = 1900 + yy if yy >= 57 else 2000 + yy
    day_of_year = float(line1[20:32])
    epoch_utc = datetime(year, 1, 1, tzinfo=timezone.utc) + timedelta(days=day_of_year - 1)

    # --- B* drag term: " 34123-4" -> 0.34123e-4 ---
    b = line1[53:61]
    bstar = float(b[0] + "0." + b[1:6]) * 10 ** int(b[6:8])

    return DecodedTLE(
        norad_id=int(line1[2:7]),
        epoch_utc=epoch_utc,
        inclination_deg=float(line2[8:16]),
        raan_deg=float(line2[17:25]),
        eccentricity=float("0." + line2[26:33]),
        arg_perigee_deg=float(line2[34:42]),
        mean_anomaly_deg=float(line2[43:51]),
        mean_motion_rev_per_day=float(line2[52:63]),
        bstar_per_earth_radii=bstar,
    )


def tle_age_hours(epoch_utc: datetime, now_utc: datetime | None = None) -> float:
    """Hours between the TLE epoch and now (or a given time)."""
    if now_utc is None:
        now_utc = datetime.now(timezone.utc)
    return (now_utc - epoch_utc).total_seconds() / 3600


def sgp4_states(line1: str, line2: str, times_utc: list[datetime]) -> tuple[np.ndarray, np.ndarray]:
    """TEME position (km) and velocity (km/s) at each UTC time, via SGP4."""
    sat = Satrec.twoline2rv(line1, line2)
    r_list, v_list = [], []
    for t in times_utc:
        jd, fr = jday(t.year, t.month, t.day, t.hour, t.minute, t.second + t.microsecond / 1e6)
        e, r, v = sat.sgp4(jd, fr)
        if e != 0:
            raise RuntimeError(f"SGP4 error code {e} at {t.isoformat()}")
        r_list.append(r)
        v_list.append(v)
    return np.array(r_list), np.array(v_list)