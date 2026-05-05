"""
FastF1 helpers: cache setup, event/session download, and lap filtering.
Cache is always enabled for this module.
"""

import asyncio
from pathlib import Path
from typing import Any, Literal, Union

import fastf1
from fastf1.core import Laps, Session

# -----------------------------------------------------------------------------
# Cache (always enabled)
# -----------------------------------------------------------------------------

_DEFAULT_CACHE_DIR = Path.cwd() / "f1_cache"


def enable_cache(cache_dir: Union[str, Path] | None = None) -> None:
    """Enable FastF1's built-in cache. Called automatically at import."""
    path = Path(cache_dir) if cache_dir else _DEFAULT_CACHE_DIR
    path.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(cache_dir=str(path.resolve()))


# Enable cache as soon as this module is imported.
enable_cache()

# -----------------------------------------------------------------------------
# Session types we support (qualifying, race, sprint only)
# -----------------------------------------------------------------------------

SessionType = Literal["Q", "R", "Sprint"]
ALLOWED_SESSION_TYPES: tuple[str, ...] = ("Q", "R", "Sprint")


def _validate_session_type(session_type: str) -> None:
    if session_type not in ALLOWED_SESSION_TYPES:
        raise ValueError(
            f"session_type must be one of {ALLOWED_SESSION_TYPES}, got {session_type!r}"
        )


# -----------------------------------------------------------------------------
# 1. Download an event's session data (Q, R, Sprint only)
# -----------------------------------------------------------------------------


def _download_event_session_sync(
    year: int,
    gp: Union[int, str],
    session_type: SessionType,
) -> Session:
    """Blocking implementation: get session and load data. Run in thread from async."""
    session = fastf1.get_session(year, gp, session_type)
    session.load()
    return session


async def download_event_session(
    year: int,
    gp: Union[int, str],
    session_type: SessionType,
) -> Session:
    """
    Load and return a single session for an event (qualifying, race, or sprint).

    Data is fetched and stored via FastF1's cache. Only these session types
    are supported: 'Q' (qualifying), 'R' (race), 'Sprint' (sprint race).
    Runs the blocking FastF1 I/O in a thread so the event loop is not blocked.

    Args:
        year: Championship year (e.g. 2024).
        gp: Round number (1–24) or event name/location (e.g. 'Bahrain', 'Monaco').
        session_type: One of 'Q', 'R', 'Sprint'.

    Returns:
        Loaded Session object (with laps, results, etc. available).

    Raises:
        ValueError: If session_type is not one of 'Q', 'R', 'Sprint'.
    """
    _validate_session_type(session_type)
    return await asyncio.to_thread(_download_event_session_sync, year, gp, session_type)


# -----------------------------------------------------------------------------
# 2. Filter laps by driver
# -----------------------------------------------------------------------------


def get_driver_laps(
    session: Session,
    driver_identifier: Union[str, int],
) -> str:
    """
    Return all laps for a single driver in the given session.

    Args:
        session: A loaded FastF1 Session (e.g. from download_event_session).
        driver_identifier: Driver's three-letter abbreviation (e.g. 'VER', 'HAM')
            or driver number (e.g. 1, 44).

    Returns:
        Laps object containing only that driver's laps.
    """
    return session.laps.pick_drivers([driver_identifier]).to_html()

# Function to retrieve telemetry for a particular driver on a particular lap.
def get_driver_telemetry_by_lap(
    session: Session,
    driver_identifier: Union[str, int],
    lap_number: int,
) -> dict[str, Any]:
    """
    Retrieve LLM-friendly telemetry payload for one driver lap.
    Args:
        session: A loaded FastF1 Session (e.g. from download_event_session).
        driver_identifier: Driver's three-letter abbreviation (e.g. 'VER', 'HAM')
        or driver number (e.g. 1, 44).
        lap_number: The lap number to retrieve telemetry for.
    Returns:
        A dictionary with:
        - metadata: event/session/driver/lap context
        - channels: plot-ready telemetry arrays
        - summary: compact metrics for quick reasoning
        - notes: caveats about unavailable channels
    """
    driver_laps = session.laps.pick_drivers([driver_identifier])
    lap_rows = driver_laps[driver_laps["LapNumber"] == lap_number]

    if lap_rows.empty:
        raise ValueError(
            f"No lap {lap_number} found for driver {driver_identifier!r} in this session."
        )

    lap = lap_rows.iloc[0]
    car_data = lap.get_car_data().add_distance().add_relative_distance()

    required_channels = [
        "Time",
        "Distance",
        "RelativeDistance",
        "Speed",
        "RPM",
        "nGear",
        "Throttle",
        "Brake",
        "DRS",
    ]
    available_channels = [name for name in required_channels if name in car_data.columns]
    telemetry = car_data[available_channels].copy()

    # FastF1 does not expose ERS deployment directly; this proxy helps downstream
    # plotting/reasoning until true ERS channels become available.
    telemetry["EnergyDeployProxy"] = (
        telemetry["Speed"].fillna(0) * telemetry["Throttle"].fillna(0) / 100.0
    )

    gear_shifts = int(telemetry["nGear"].fillna(method="ffill").diff().ne(0).sum())
    full_throttle_pct = float((telemetry["Throttle"] >= 95).mean() * 100)
    brake_usage_pct = float(telemetry["Brake"].astype(bool).mean() * 100)

    return {
        "metadata": {
            "year": int(session.event.year),
            "event_name": str(session.event["EventName"]),
            "round": int(session.event["RoundNumber"]),
            "session_name": str(session.name),
            "session_type": str(session.session_info.get("Type", session.name)),
            "driver": str(lap["Driver"]),
            "driver_number": str(lap["DriverNumber"]),
            "team": str(lap.get("Team", "")),
            "lap_number": int(lap["LapNumber"]),
            "lap_time_seconds": (
                float(lap["LapTime"].total_seconds()) if lap["LapTime"] is not None else None
            ),
            "stint": int(lap["Stint"]) if lap["Stint"] is not None else None,
            "tire_compound": str(lap.get("Compound", "")),
            "is_personal_best": bool(lap.get("IsPersonalBest", False)),
        },
        "channels": {
            "time_s": telemetry["Time"].dt.total_seconds().tolist(),
            "distance_m": telemetry["Distance"].tolist(),
            "relative_distance": telemetry["RelativeDistance"].tolist(),
            "speed_kph": telemetry["Speed"].tolist(),
            "rpm": telemetry["RPM"].tolist(),
            "gear": telemetry["nGear"].tolist(),
            "throttle_pct": telemetry["Throttle"].tolist(),
            "brake_on": telemetry["Brake"].astype(bool).tolist(),
            "drs": telemetry["DRS"].tolist(),
            "energy_deploy_proxy": telemetry["EnergyDeployProxy"].tolist(),
        },
        "summary": {
            "sample_count": int(len(telemetry)),
            "speed_min_kph": float(telemetry["Speed"].min()),
            "speed_max_kph": float(telemetry["Speed"].max()),
            "speed_mean_kph": float(telemetry["Speed"].mean()),
            "gear_shift_count": gear_shifts,
            "full_throttle_pct": full_throttle_pct,
            "brake_usage_pct": brake_usage_pct,
            "drs_active_samples": int((telemetry["DRS"] > 0).sum()),
            "energy_proxy_peak": float(telemetry["EnergyDeployProxy"].max()),
            "energy_proxy_mean": float(telemetry["EnergyDeployProxy"].mean()),
        },
        "notes": [
            "ERS state/deployment is not publicly available in FastF1 telemetry.",
            "energy_deploy_proxy is a derived metric from speed and throttle, not true ERS.",
            "Use distance_m or relative_distance to align overlays across laps/drivers.",
        ],
    }