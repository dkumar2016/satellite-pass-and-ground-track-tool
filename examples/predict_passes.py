"""Print upcoming ISS passes over San Francisco."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from passtool.passes import find_passes
from passtool.tle import decode_tle, fetch_tle, tle_age_hours

NORAD_ID = 25544                                  # ISS
STATION = (37.77, -122.42, 0.0)                   # San Francisco (lat, lon, alt km)
LOCAL = ZoneInfo("America/Los_Angeles")

name, line1, line2 = fetch_tle(NORAD_ID)
tle = decode_tle(line1, line2)
start = datetime.now(timezone.utc).replace(microsecond=0)

print(f"{name}  TLE epoch {tle.epoch_utc:%Y-%m-%d %H:%M} UTC  (age {tle_age_hours(tle.epoch_utc):.1f} h)")
print(f"Passes over San Francisco above 10 deg, next 24 h from {start:%Y-%m-%d %H:%M} UTC\n")
print(f"{'AOS (local)':<20}{'TCA (local)':<20}{'LOS (local)':<20}{'Max el deg':>11}{'Dur':>8}")

for p in find_passes(line1, line2, STATION, start, hours=24):
    print(f"{p.aos_utc.astimezone(LOCAL):%a %H:%M:%S}".ljust(20)
          + f"{p.tca_utc.astimezone(LOCAL):%a %H:%M:%S}".ljust(20)
          + f"{p.los_utc.astimezone(LOCAL):%a %H:%M:%S}".ljust(20)
          + f"{p.max_elevation_deg:11.1f}"
          + f"{p.duration_s / 60:7.1f}m")