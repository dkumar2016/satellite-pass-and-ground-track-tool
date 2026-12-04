from datetime import timedelta
from pathlib import Path

from passtool.constants import ELEVATION_MASK_DEG
from passtool.passes import elevation_azimuth, find_passes
from passtool.tle import _split_tle_text, decode_tle

FIXTURE = Path(__file__).parent / "fixtures" / "iss.tle"
SAN_FRANCISCO = (37.77, -122.42, 0.0)


def iss_passes():
    name, line1, line2 = _split_tle_text(FIXTURE.read_text())
    start = decode_tle(line1, line2).epoch_utc
    return line1, line2, find_passes(line1, line2, SAN_FRANCISCO, start, hours=24)


def test_finds_some_passes_in_a_day():
    _, _, passes = iss_passes()
    assert 1 <= len(passes) <= 12


def test_each_pass_is_ordered_and_short():
    _, _, passes = iss_passes()
    for p in passes:
        assert p.aos_utc < p.tca_utc < p.los_utc
        assert 0 < p.duration_s < 15 * 60


def test_max_elevation_is_within_bounds():
    _, _, passes = iss_passes()
    for p in passes:
        assert ELEVATION_MASK_DEG <= p.max_elevation_deg <= 90


def test_elevation_at_aos_and_los_is_the_mask():
    line1, line2, passes = iss_passes()
    for p in passes:
        el_aos, _ = elevation_azimuth(line1, line2, SAN_FRANCISCO, p.aos_utc)
        el_los, _ = elevation_azimuth(line1, line2, SAN_FRANCISCO, p.los_utc)
        assert abs(el_aos - ELEVATION_MASK_DEG) < 0.2
        assert abs(el_los - ELEVATION_MASK_DEG) < 0.2


def test_passes_are_in_time_order():
    _, _, passes = iss_passes()
    for earlier, later in zip(passes, passes[1:]):
        assert earlier.los_utc < later.aos_utc