"""Cross-check passtool's pass predictions against Skyfield.

Run:  python -m validation.skyfield_check
"""
from datetime import datetime, timedelta, timezone

from skyfield.api import EarthSatellite, load, wgs84

from passtool.passes import find_passes

TS = load.timescale()


def skyfield_passes(line1, line2, station, start_utc, hours=24.0, mask_deg=10.0):
    """Complete passes from Skyfield as dicts: aos, tca, los (UTC datetimes), max_el_deg."""
    lat, lon, alt_km = station
    sat = EarthSatellite(line1, line2, "sat", TS)
    site = wgs84.latlon(lat, lon, elevation_m=alt_km * 1000)
    t0 = TS.from_datetime(start_utc)
    t1 = TS.from_datetime(start_utc + timedelta(hours=hours))
    times, events = sat.find_events(site, t0, t1, altitude_degrees=mask_deg)

    passes, current = [], None
    for t, event in zip(times, events):
        if event == 0:                                   # rise
            current = {"aos": t.utc_datetime()}
        elif event == 1 and current is not None:         # culmination
            current["tca"] = t.utc_datetime()
            current["max_el_deg"] = (sat - site).at(t).altaz()[0].degrees
        elif event == 2 and current is not None:         # set
            current["los"] = t.utc_datetime()
            if "tca" in current:
                passes.append(current)
            current = None
    return passes


def compare(line1, line2, station, start_utc, hours=24.0):
    """Pair each passtool pass with Skyfield's nearest one; return the differences."""
    ours = find_passes(line1, line2, station, start_utc, hours=hours)
    theirs = skyfield_passes(line1, line2, station, start_utc, hours=hours)
    rows = []
    for p in ours:
        match = min(theirs, key=lambda s: abs((s["aos"] - p.aos_utc).total_seconds()))
        rows.append({
            "aos_utc": p.aos_utc,
            "d_aos_s": (p.aos_utc - match["aos"]).total_seconds(),
            "d_tca_s": (p.tca_utc - match["tca"]).total_seconds(),
            "d_los_s": (p.los_utc - match["los"]).total_seconds(),
            "d_max_el_deg": p.max_elevation_deg - match["max_el_deg"],
        })
    return ours, theirs, rows


if __name__ == "__main__":
    from passtool.tle import decode_tle, fetch_tle

    station = (37.77, -122.42, 0.0)                      # San Francisco
    name, line1, line2 = fetch_tle(25544)
    start = datetime.now(timezone.utc).replace(microsecond=0)
    ours, theirs, rows = compare(line1, line2, station, start)

    print(f"{name}, TLE epoch {decode_tle(line1, line2).epoch_utc:%Y-%m-%d %H:%M} UTC")
    print(f"passtool found {len(ours)} passes, Skyfield found {len(theirs)}\n")
    print(f"{'AOS (UTC)':<22}{'dAOS s':>8}{'dTCA s':>8}{'dLOS s':>8}{'dMaxEl deg':>12}")
    for r in rows:
        print(f"{r['aos_utc']:%Y-%m-%d %H:%M:%S}".ljust(22)
              + f"{r['d_aos_s']:8.1f}{r['d_tca_s']:8.1f}{r['d_los_s']:8.1f}{r['d_max_el_deg']:12.3f}")