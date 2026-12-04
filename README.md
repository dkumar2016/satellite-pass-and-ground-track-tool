# satellite-pass-and-ground-track-tool

[![tests](https://github.com/dkumar2016/satellite-pass-and-ground-track-tool/actions/workflows/tests.yml/badge.svg)](https://github.com/dkumar2016/satellite-pass-and-ground-track-tool/actions/workflows/tests.yml)

Satellite pass prediction, ground tracks and eclipse detection from real TLEs: when a satellite is visible from a ground station, where it is over the Earth, and when it is in Earth's shadow. Results are validated against Skyfield.

**Status:** pass prediction works and is validated. TLEs are fetched from CelesTrak (cached), checked and decoded by hand, propagated with SGP4, converted to look angles from a ground station, and turned into AOS / TCA / LOS pass tables that agree with Skyfield to under a second. Ground tracks, eclipses and the multi-station case study are next.

## Results so far

### ISS passes over San Francisco

24 hours from 2026-12-04 23:32 UTC, 10° elevation mask. TLE: `data/tle_snapshots/iss_2026-12-04.tle` (epoch 2026-12-04 13:17 UTC). Times are US Pacific.

```text
AOS (local)         TCA (local)         LOS (local)          Max el deg    Dur
Fri 16:37:41        Fri 16:40:57        Fri 16:44:12               55.8   6.5m
Sat 07:44:35        Sat 07:45:56        Sat 07:47:16               12.0   2.7m
Sat 09:19:00        Sat 09:22:18        Sat 09:25:36               61.7   6.6m
Sat 10:57:58        Sat 10:59:36        Sat 11:01:14               12.9   3.3m
Sat 14:13:43        Sat 14:15:37        Sat 14:17:31               14.2   3.8m
```

### Validation against Skyfield

The same TLE and station run through Skyfield's `find_events`. Differences are passtool minus Skyfield. passtool found 5 passes; Skyfield found 5.

```text
AOS (UTC)               dAOS s  dTCA s  dLOS s  dMaxEl deg
2026-12-05 00:37:41        0.4     0.3    -0.5       0.002
2026-12-05 15:44:35        0.2    -0.3     0.1      -0.000
2026-12-05 17:19:00       -0.1    -0.2    -0.0       0.002
2026-12-05 18:57:59        0.2     0.3     0.2       0.000
2026-12-05 22:13:44        0.1     0.1     0.1      -0.000
```

| | Worst difference |
| --- | --- |
| AOS | 0.4 s |
| TCA | 0.3 s |
| LOS | 0.5 s |
| Max elevation | 0.002° |

**Why not zero:** passtool refines horizon crossings by bisection to 1 s and samples TCA every 1 s, so sub-second differences are expected. The two physics simplifications below are too small to show at this level. `tests/test_skyfield.py` holds this agreement in CI.

## How it works

1. **Fetch** the latest TLE from CelesTrak's GP API (`FORMAT=TLE`), cached for 2 hours to match CelesTrak's update rate. Non-200 responses raise and are never retried; bad responses are never cached.
2. **Validate and decode by hand:** line lengths, checksums and matching NORAD IDs, then epoch, inclination, RAAN, eccentricity, argument of perigee, mean anomaly, mean motion and B*. Checked against the `sgp4` library.
3. **Check TLE age:** time since the epoch, separate from how recently the file was downloaded.
4. **Propagate with SGP4:** position and velocity in TEME.
5. **Rotate to Earth-fixed (ECEF)** using GMST (IAU-82), checked against `sgp4`'s own GMST.
6. **Station position** on the WGS-84 ellipsoid, then the station-to-satellite vector in local East-North-Up, giving **elevation, azimuth and range**.
7. **Find passes:** scan elevation every 30 s, refine each 10° crossing by bisection to 1 s, and find the maximum elevation at 1 s steps.

## Known limitations

- UTC is used in place of UT1 (under 1 s) and polar motion is ignored.
- One station and one satellite at a time for now.
- Passes already in progress at the start of the window, or cut off at the end, are skipped.
- **TLE format only.** CelesTrak ran out of 5-digit catalog numbers on 2026-07-11; newer objects have 6-digit numbers that only come in OMM formats (CSV, JSON, XML). The ISS, AQUA and Iridium satellites here still have TLEs.

## Roadmap

- [x] Repo structure, input data (satellites and stations), constants, setup tests and CI
- [x] TLE fetching from CelesTrak with caching; checksum validation; decoding by hand, checked against sgp4
- [x] SGP4 propagation; TLE age
- [x] Frames: GMST, TEME → ECEF, WGS-84 station position, azimuth / elevation / range
- [x] Pass prediction (AOS / TCA / LOS) with a Skyfield cross-check, within 1 s
- [ ] Time scales with Astropy (UTC / TT / UT1); ECEF → latitude, longitude, altitude
- [ ] Ground tracks
- [ ] Sun position and beta angle
- [ ] Eclipse detection: cylindrical, then conical; cross-check with Skyfield
- [ ] SGP4 vs numerical propagation over one day
- [ ] 72-hour multi-station pass table and ground-track figures
- [ ] Eclipse duration over a year vs beta angle; battery state of charge through eclipse
- [ ] OMM input (for 6-digit catalog numbers)

## Planned case study

Three satellites over three ground stations for 72 hours, using the latest TLEs from CelesTrak.

| Satellite | NORAD ID | Why |
| --- | --- | --- |
| ISS (ZARYA) | 25544 | 51.6° inclination, low LEO |
| AQUA | 27424 | Sun-synchronous, polar |
| IRIDIUM 176 | 43923 | 86.6° inclination, constellation member |

| Station | Latitude | Longitude |
| --- | --- | --- |
| San Francisco | 37.77° N | 122.42° W |
| Azores (Ponta Delgada) | 37.74° N | 25.68° W |
| Punta Arenas | 53.16° S | 70.92° W |

Station altitudes are taken as sea level for now.

## Structure

```text
passtool/
    constants.py   μ, Earth radius and flattening, Earth rotation, Sun constants, 10° mask, paths
    sites.py       read the stations and satellites
    tle.py         fetch (cached), validate, decode by hand, TLE age, propagate with SGP4   ✓
    frames.py      GMST; TEME → ECEF; WGS-84 station position; azimuth / elevation / range  ✓
    passes.py      AOS / TCA / LOS pass finder                                             ✓
    sun.py         Sun position and beta angle (planned)
    eclipse.py     cylindrical and conical shadow models (planned)
    battery.py     battery state of charge through eclipse (planned)
data/              satellites.csv, stations.csv; tle_snapshots/ (TLEs behind published results)
examples/          predict_passes.py: pass table for the ISS over San Francisco
validation/        skyfield_check.py: pass-time comparison against Skyfield
tests/             pytest: TLE handling, frames, passes, Skyfield agreement (29 tests)
output/            saved results
cache/             downloaded TLEs (not committed)
DEBUG_LOG.md       problems hit while building, and how they were found and fixed
```

## Install and run

```text
python -m pip install -r requirements.txt
python -m pytest -v                       # all tests (offline, using a saved TLE)
python -m examples.predict_passes         # ISS passes over San Francisco, next 24 h
python -m validation.skyfield_check       # compare with Skyfield
```

## Conventions

Units are in variable names (`_km`, `_s`, `_deg`). Times are UTC unless stated; local time is used only for display. SGP4 states are in TEME; station geometry uses ECEF on the WGS-84 ellipsoid.

## Related repos

- **numerical-orbit-propagator:** numerical propagation with plug-in forces (two-body, J2), planned for the SGP4 comparison
- **orbit-state-vector-toolkit:** orbital elements ↔ state vectors, Kepler's equation