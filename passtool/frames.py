"""Time scales and frames.

    julian_date(t)                  -> Julian date of a UTC datetime
    gmst_rad(t)                     -> Greenwich Mean Sidereal Time (IAU-82), radians
    teme_to_ecef(r, t)              -> Earth-fixed position (rotate by GMST)
    geodetic_to_ecef(lat, lon, alt) -> station position on WGS-84, km
    topocentric(r_ecef, station)    -> elevation, azimuth, range seen from a station
"""

import math
from datetime import datetime

import numpy as np
from sgp4.api import jday

from passtool.constants import DAY_S, FLATTENING, R_EARTH_KM

E2 = FLATTENING * (2.0 - FLATTENING)     # WGS-84 eccentricity squared


def julian_date(t_utc: datetime) -> float:
    """Julian date of a UTC datetime."""
    jd, fr = jday(t_utc.year, t_utc.month, t_utc.day,
                  t_utc.hour, t_utc.minute, t_utc.second + t_utc.microsecond / 1e6)
    return jd + fr

def gmst_rad(t_utc: datetime) -> float:
    """Greenwich Mean Sidereal Time in radians (IAU-82; UTC used in place of UT1)."""
    T = (julian_date(t_utc) - 2451545.0) / 36525.0          # Julian centuries since J2000
    gmst_s = (67310.54841
              + (876600.0 * 3600.0 + 8640184.812866) * T
              + 0.093104 * T**2
              - 6.2e-6 * T**3)                               # seconds of time
    return (gmst_s % DAY_S) / DAY_S * 2.0 * math.pi

def teme_to_ecef(r_teme_km: np.ndarray, t_utc: datetime) -> np.ndarray:
    """Rotate a TEME position into Earth-fixed coordinates at time t (ignores polar motion)."""
    theta = gmst_rad(t_utc)
    c, s = math.cos(theta), math.sin(theta)
    x, y, z = r_teme_km
    return np.array([c * x + s * y, -s * x + c * y, z])

def geodetic_to_ecef(lat_deg: float, lon_deg: float, alt_km: float) -> np.ndarray:
    """Station position in ECEF (km) from WGS-84 latitude, longitude and altitude."""
    lat, lon = math.radians(lat_deg), math.radians(lon_deg)
    N = R_EARTH_KM / math.sqrt(1.0 - E2 * math.sin(lat) ** 2)   # radius of curvature
    x = (N + alt_km) * math.cos(lat) * math.cos(lon)
    y = (N + alt_km) * math.cos(lat) * math.sin(lon)
    z = (N * (1.0 - E2) + alt_km) * math.sin(lat)
    return np.array([x, y, z])

def topocentric(r_sat_ecef_km: np.ndarray,
                station: tuple[float, float, float]) -> tuple[float, float, float]:
    """Elevation (deg), azimuth (deg) and range (km) of a satellite seen from a station.

    station = (lat_deg, lon_deg, alt_km); west longitudes are negative.
    """
    lat_deg, lon_deg, alt_km = station
    rho = r_sat_ecef_km - geodetic_to_ecef(lat_deg, lon_deg, alt_km)   # station -> satellite
    lat, lon = math.radians(lat_deg), math.radians(lon_deg)
    sl, cl, sp, cp = math.sin(lon), math.cos(lon), math.sin(lat), math.cos(lat)
    east = -sl * rho[0] + cl * rho[1]
    north = -sp * cl * rho[0] - sp * sl * rho[1] + cp * rho[2]
    up = cp * cl * rho[0] + cp * sl * rho[1] + sp * rho[2]
    range_km = float(np.linalg.norm(rho))
    elevation_deg = math.degrees(math.asin(up / range_km))
    azimuth_deg = math.degrees(math.atan2(east, north)) % 360.0
    return elevation_deg, azimuth_deg, range_km
