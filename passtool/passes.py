"""Pass prediction: when a satellite is above the elevation mask at a ground station.

    elevation_azimuth(line1, line2, station, t) -> elevation and azimuth at one time
    find_passes(line1, line2, station, start, hours) -> list of Pass (AOS, TCA, LOS)
"""
from dataclasses import dataclass
from datetime import datetime, timedelta

from passtool.constants import ELEVATION_MASK_DEG
from passtool.frames import teme_to_ecef, topocentric
from passtool.tle import sgp4_states


@dataclass
class Pass:
    aos_utc: datetime
    tca_utc: datetime
    los_utc: datetime
    max_elevation_deg: float
    aos_azimuth_deg: float
    los_azimuth_deg: float

    @property
    def duration_s(self) -> float:
        return (self.los_utc - self.aos_utc).total_seconds()

def elevation_azimuth(line1: str, line2: str, station: tuple, t_utc: datetime) -> tuple[float, float]:
    """Elevation and azimuth (deg) of the satellite from the station at one UTC time."""
    r, _ = sgp4_states(line1, line2, [t_utc])
    elevation_deg, azimuth_deg, _ = topocentric(teme_to_ecef(r[0], t_utc), station)
    return elevation_deg, azimuth_deg


def _refine_crossing(line1, line2, station, t_before, t_after, mask_deg, tol_s=1.0):
    """Narrow down when elevation crosses the mask, between two times that bracket it."""
    def above(t):
        return elevation_azimuth(line1, line2, station, t)[0] >= mask_deg

    side_before = above(t_before)
    while (t_after - t_before).total_seconds() > tol_s:
        mid = t_before + (t_after - t_before) / 2
        if above(mid) == side_before:
            t_before = mid          # crossing is in the second half
        else:
            t_after = mid           # crossing is in the first half
    return t_before + (t_after - t_before) / 2

def find_passes(line1: str, line2: str, station: tuple, start_utc: datetime,
                hours: float = 24.0, step_s: float = 30.0,
                mask_deg: float = ELEVATION_MASK_DEG) -> list[Pass]:
    """All complete passes above the mask within the time window."""
    n_steps = int(hours * 3600 / step_s) + 1
    times = [start_utc + timedelta(seconds=i * step_s) for i in range(n_steps)]

    # 1. coarse scan: elevation at every step
    r_teme, _ = sgp4_states(line1, line2, times)
    elevations = [topocentric(teme_to_ecef(r, t), station)[0] for r, t in zip(r_teme, times)]

    passes = []
    aos = None
    for i in range(1, len(times)):
        was_up = elevations[i - 1] >= mask_deg
        is_up = elevations[i] >= mask_deg

        # 2. rise: below -> above
        if not was_up and is_up:
            aos = _refine_crossing(line1, line2, station, times[i - 1], times[i], mask_deg)

        # 2. set: above -> below (only if we saw the rise, so passes are complete)
        elif was_up and not is_up and aos is not None:
            los = _refine_crossing(line1, line2, station, times[i - 1], times[i], mask_deg)

            # 3. TCA: highest elevation, checking every second between AOS and LOS
            n = int((los - aos).total_seconds())
            samples = [aos + timedelta(seconds=k) for k in range(n + 1)]
            elev_az = [elevation_azimuth(line1, line2, station, t) for t in samples]
            k_max = max(range(len(samples)), key=lambda k: elev_az[k][0])

            passes.append(Pass(
                aos_utc=aos,
                tca_utc=samples[k_max],
                los_utc=los,
                max_elevation_deg=elev_az[k_max][0],
                aos_azimuth_deg=elev_az[0][1],
                los_azimuth_deg=elev_az[-1][1],
            ))
            aos = None
    return passes