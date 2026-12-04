import math
from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest
from sgp4.api import Satrec

from passtool.tle import (
    build_url,
    _split_tle_text,
    tle_checksum,
    decode_tle,
    tle_age_hours,
    sgp4_states,
)



FIXTURE = Path(__file__).parent / "fixtures" / "iss.tle"


def test_build_url_iss():
    url, params = build_url(25544)
    assert params["CATNR"] == 25544
    assert params["FORMAT"] == "TLE"
    assert url.endswith("gp.php")


def test_build_url_rejects_bad_id():
    with pytest.raises(ValueError):
        build_url(0)

def load_fixture_lines():
    """Return (name, line1, line2) from the saved ISS TLE."""
    return _split_tle_text(FIXTURE.read_text())


def test_checksum_matches_real_lines():
    name, line1, line2 = load_fixture_lines()
    assert tle_checksum(line1) == int(line1[68])
    assert tle_checksum(line2) == int(line2[68])


def test_checksum_catches_a_corrupted_digit():
    name, line1, line2 = load_fixture_lines()
    pos = 20                                    # a digit inside the epoch field
    old = line1[pos]
    new = "1" if old != "1" else "2"            # always a different digit
    bad_line = line1[:pos] + new + line1[pos + 1:]
    assert tle_checksum(bad_line) != int(bad_line[68])


def test_decode_fixture_basic_values():
    name, line1, line2 = load_fixture_lines()
    tle = decode_tle(line1, line2)
    assert tle.norad_id == 25544
    assert 51 < tle.inclination_deg < 52
    assert 15 < tle.mean_motion_rev_per_day < 16


def test_hand_decode_matches_sgp4():
    name, line1, line2 = load_fixture_lines()
    tle = decode_tle(line1, line2)
    sat = Satrec.twoline2rv(line1, line2)          # sgp4 stores angles in radians
    assert math.isclose(math.degrees(sat.inclo), tle.inclination_deg, abs_tol=1e-6)
    assert math.isclose(math.degrees(sat.nodeo), tle.raan_deg, abs_tol=1e-6)
    assert math.isclose(sat.ecco, tle.eccentricity, abs_tol=1e-9)
    assert math.isclose(sat.bstar, tle.bstar_per_earth_radii, rel_tol=1e-9)


def test_decode_rejects_corrupted_line():
    name, line1, line2 = load_fixture_lines()
    pos = 20
    new = "1" if line1[pos] != "1" else "2"
    bad_line = line1[:pos] + new + line1[pos + 1:]
    with pytest.raises(ValueError):
        decode_tle(bad_line, line2)


def test_decode_rejects_short_line():
    name, line1, line2 = load_fixture_lines()
    with pytest.raises(ValueError):
        decode_tle(line1[:68], line2)

def test_sgp4_state_at_epoch_is_physical():
    name, line1, line2 = load_fixture_lines()
    epoch = decode_tle(line1, line2).epoch_utc
    r, v = sgp4_states(line1, line2, [epoch])
    altitude_km = np.linalg.norm(r[0]) - 6378.137
    speed_km_s = np.linalg.norm(v[0])
    assert 380 < altitude_km < 440
    assert 7.5 < speed_km_s < 7.8


def test_sgp4_states_shape_for_many_times():
    name, line1, line2 = load_fixture_lines()
    epoch = decode_tle(line1, line2).epoch_utc
    times = [epoch + timedelta(minutes=m) for m in range(0, 100, 10)]
    r, v = sgp4_states(line1, line2, times)
    assert r.shape == (10, 3)
    assert v.shape == (10, 3)


def test_tle_age_hours_with_fixed_now():
    name, line1, line2 = load_fixture_lines()
    epoch = decode_tle(line1, line2).epoch_utc
    assert tle_age_hours(epoch, now_utc=epoch + timedelta(hours=6)) == 6