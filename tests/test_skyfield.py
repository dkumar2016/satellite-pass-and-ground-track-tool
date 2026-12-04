from pathlib import Path

from passtool.tle import _split_tle_text, decode_tle
from validation.skyfield_check import compare

FIXTURE = Path(__file__).parent / "fixtures" / "iss.tle"
SAN_FRANCISCO = (37.77, -122.42, 0.0)


def test_pass_times_agree_with_skyfield():
    name, line1, line2 = _split_tle_text(FIXTURE.read_text())
    start = decode_tle(line1, line2).epoch_utc
    ours, theirs, rows = compare(line1, line2, SAN_FRANCISCO, start, hours=24)

    assert len(ours) == len(theirs)
    for r in rows:
        assert abs(r["d_aos_s"]) < 1.5
        assert abs(r["d_los_s"]) < 1.5
        assert abs(r["d_tca_s"]) < 2
        assert abs(r["d_max_el_deg"]) < 0.01