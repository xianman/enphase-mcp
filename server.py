"""
Enphase Solar MCP Server (read-only).

Exposes Enphase Developer API v4 endpoints as MCP tools for Claude Desktop.
"""

from datetime import datetime
from typing import Any

from dotenv import load_dotenv

load_dotenv()

from mcp.server.fastmcp import FastMCP  # noqa: E402

from enphase_client import EnphaseClient  # noqa: E402

mcp = FastMCP("enphase-solar")
client = EnphaseClient()


@mcp.tool()
def get_systems() -> dict[str, Any]:
    """
    List all Enphase systems associated with the developer account.
    Use this to discover your system_id if you don't know it.
    """
    return client.get("/systems")


@mcp.tool()
def get_system_summary() -> dict[str, Any]:
    """
    Current snapshot: latest production power (W), today's energy so far (Wh),
    lifetime energy, status, and last report time.
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/summary")


@mcp.tool()
def get_lifetime_production(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """
    Daily production totals (Wh) across a date range. Best for historical trend
    questions like "how did last week compare to the week before".

    Args:
        start_date: YYYY-MM-DD. Defaults to system operational date.
        end_date: YYYY-MM-DD. Defaults to today.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return client.get(f"/systems/{sid}/energy_lifetime", params=params)


@mcp.tool()
def get_production_telemetry(
    start_date: str | None = None,
    granularity: str = "day",
) -> dict[str, Any]:
    """
    Granular production telemetry from the production meter.
    Useful for intra-day curves and finding peak production times.

    Args:
        start_date: YYYY-MM-DD. Defaults to today.
        granularity: '15mins', 'day', or 'week'.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {"granularity": granularity}
    if start_date:
        params["start_at"] = _date_to_unix(start_date)
    return client.get(f"/systems/{sid}/telemetry/production_meter", params=params)


@mcp.tool()
def get_consumption_telemetry(
    start_date: str | None = None,
    granularity: str = "day",
) -> dict[str, Any]:
    """
    Granular consumption telemetry from the consumption meter.
    Pair with production telemetry to see net flow at any point in the day.

    Args:
        start_date: YYYY-MM-DD. Defaults to today.
        granularity: '15mins', 'day', or 'week'.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {"granularity": granularity}
    if start_date:
        params["start_at"] = _date_to_unix(start_date)
    return client.get(f"/systems/{sid}/telemetry/consumption_meter", params=params)


@mcp.tool()
def get_battery_telemetry(
    start_date: str | None = None,
    granularity: str = "day",
) -> dict[str, Any]:
    """
    Battery telemetry: state of charge (%), charging power, discharging power.

    Args:
        start_date: YYYY-MM-DD. Defaults to today.
        granularity: '15mins', 'day', or 'week'.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {"granularity": granularity}
    if start_date:
        params["start_at"] = _date_to_unix(start_date)
    return client.get(f"/systems/{sid}/telemetry/battery", params=params)


@mcp.tool()
def get_devices() -> dict[str, Any]:
    """
    All devices in the system: microinverters, batteries, meters.
    Includes lifetime production per microinverter — useful for spotting
    underperforming panels.
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/devices")


def _date_to_unix(date_str: str) -> int:
    """Convert a YYYY-MM-DD date string to a unix timestamp at midnight local time."""
    return int(datetime.strptime(date_str, "%Y-%m-%d").timestamp())


if __name__ == "__main__":
    mcp.run()
