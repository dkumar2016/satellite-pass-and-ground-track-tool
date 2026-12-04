import math
from datetime import datetime, timezone

import numpy as np
from sgp4.propagation import gstime

from passtool.constants import FLATTENING, R_EARTH_KM
from passtool.frames import geodetic_to_ecef, gmst_rad, julian_date, teme_to_ecef, topocentric

T_FIXED = datetime(2026, 12, 4, 0, 0, 0, tzinfo=timezone.utc)


def test_gmst_matches_sgp4_library():
    assert math.isclose(gmst_rad(T_FIXED), gstime(julian_date(T_FIXED)), abs_tol=1e-9)


def test_station_on_equator_at_greenwich():
    assert np.allclose(geodetic_to_ecef(0, 0, 0), [R_EARTH_KM, 0, 0])


def test_station_at_north_pole_shows_flattening():
    polar_radius_km = R_EARTH_KM * (1 - FLATTENING)          # about 6356.752 km
    assert np.allclose(geodetic_to_ecef(90, 0, 0), [0, 0, polar_radius_km], atol=1e-6)


def test_teme_to_ecef_keeps_length_and_z():
    r = np.array([4000.0, 3000.0, 5000.0])
    r_ecef = teme_to_ecef(r, T_FIXED)
    assert math.isclose(np.linalg.norm(r_ecef), np.linalg.norm(r), rel_tol=1e-12)
    assert r_ecef[2] == r[2]


def test_satellite_straight_overhead_is_90_degrees():
    station = (37.77, -122.42, 0.0)
    sat = geodetic_to_ecef(37.77, -122.42, 400.0)             # 400 km straight up
    elevation, azimuth, range_km = topocentric(sat, station)
    assert math.isclose(elevation, 90.0, abs_tol=1e-6)
    assert math.isclose(range_km, 400.0, abs_tol=1e-6)


def test_azimuth_points_north_and_east():
    station = (0.0, 0.0, 0.0)
    _, az_north, _ = topocentric(geodetic_to_ecef(5.0, 0.0, 400.0), station)
    _, az_east, _ = topocentric(geodetic_to_ecef(0.0, 5.0, 400.0), station)
    assert math.isclose(az_north, 0.0, abs_tol=1e-6)
    assert math.isclose(az_east, 90.0, abs_tol=1e-6)