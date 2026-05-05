from typing import Any
from mcp.server.fastmcp import FastMCP
from f1 import download_event_session, get_driver_laps
from f1.src import get_driver_telemetry_by_lap
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP('formula1')


@mcp.tool()
async def get_laps_by_driver(driver_name: str, session_type: str, year: int, gp: str):
    """
    Get the laps for a driver in a session
    driver_name: The 3 name abbreviation of the driver: eg - 'HAM', 'VER', 'LEC'
    session_type: The type of session: eg - 'Q', 'R', 'Sprint'
    year: The year of the event
    gp: The name of the frand prix: eg - Monaco, Silverstone
    """
    logger.info(f"Getting laps for {driver_name} in {session_type} {year} {gp}")
    session = await download_event_session(year, gp, session_type)
    logger.info(f"Session: {session}")
    laps = get_driver_laps(session, driver_name)
    return laps

@mcp.tool()
async def get_telemetry_by_driver_and_lap(driver_name: str, lap_number: int, session_type: str, year: int, gp: str):
    """
    Get the telemetry for a driver and lap
    driver_name: The 3 name abbreviation of the driver: eg - 'HAM', 'VER', 'LEC'
    lap_number: The lap number to get the telemetry for
    session_type: The type of session: eg - 'Q', 'R', 'Sprint'
    year: The year of the event
    gp: The name of the frand prix: eg - Monaco, Silverstone
    """
    session = await download_event_session(year, gp, session_type)
    logger.info(f"Getting telemetry for {driver_name} on lap {lap_number} in {session_type} {year} {gp}")
    telemetry = get_driver_telemetry_by_lap(session, driver_name, lap_number)
    return telemetry

if __name__ == "__main__":
    print("starting mcp server")
    mcp.run()


