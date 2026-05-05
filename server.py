"""
Enphase Solar MCP Server.

Exposes Enphase Developer API v4 endpoints as MCP tools for Claude Desktop.

Read tools are always registered. Write tools (battery settings, EV charger
start/stop) are only registered when ENPHASE_ENABLE_WRITES=1 in the
environment, since they change physical equipment behavior.

Plan and hardware notes:
- Watt plan covers system details + site-level production/consumption.
  Battery, EV charger, and some telemetry endpoints may require Kilowatt+.
- EV charger tools require an Enphase IQ EV charger (not Tesla, not 3rd-party).
- Battery tools require an Enphase IQ Battery / Encharge.
- API errors propagate as-is — a 401 typically means plan upgrade needed,
  a 404 typically means you don't have the relevant hardware.
"""

import os
from datetime import datetime
from typing import Any

from dotenv import load_dotenv

load_dotenv()

from mcp.server.fastmcp import FastMCP  # noqa: E402

from enphase_client import EnphaseClient  # noqa: E402

mcp = FastMCP("enphase-solar")
client = EnphaseClient()
WRITES_ENABLED = os.environ.get("ENPHASE_ENABLE_WRITES", "").strip() in ("1", "true", "yes")


def _date_to_unix(date_str: str) -> int:
    """Convert a YYYY-MM-DD date string to a unix timestamp at midnight local time."""
    return int(datetime.strptime(date_str, "%Y-%m-%d").timestamp())


# ---------------------------------------------------------------------------
# System discovery & overview
# ---------------------------------------------------------------------------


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
def get_latest_telemetry() -> dict[str, Any]:
    """
    Last reported PV power, consumption power, and battery power in Watts.
    Lighter than get_system_summary — best for "what's happening right now".
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/latest_telemetry")


@mcp.tool()
def get_live_data() -> dict[str, Any]:
    """
    Site-level live status. Real-time-ish dashboard data.
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/live_data")


@mcp.tool()
def get_devices() -> dict[str, Any]:
    """
    All devices in the system: microinverters, batteries, meters.
    Includes lifetime production per microinverter — useful for spotting
    underperforming panels.
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/devices")


# ---------------------------------------------------------------------------
# Lifetime (daily) totals
# ---------------------------------------------------------------------------


@mcp.tool()
def get_lifetime_production(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """
    Daily production totals (Wh) across a date range.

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
def get_lifetime_consumption(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """
    Daily consumption totals (Wh) across a date range.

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
    return client.get(f"/systems/{sid}/consumption_lifetime", params=params)


@mcp.tool()
def get_lifetime_battery(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """
    Daily battery charge/discharge totals (Wh). Requires an Enphase battery.

    Args:
        start_date: YYYY-MM-DD.
        end_date: YYYY-MM-DD. Defaults to today.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return client.get(f"/systems/{sid}/battery_lifetime", params=params)


@mcp.tool()
def get_lifetime_grid_import(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """
    Daily kWh imported from the grid across a date range.
    Useful for "how much grid power did I buy this month?"

    Args:
        start_date: YYYY-MM-DD.
        end_date: YYYY-MM-DD. Defaults to today.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return client.get(f"/systems/{sid}/energy_import_lifetime", params=params)


@mcp.tool()
def get_lifetime_grid_export(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """
    Daily kWh exported to the grid across a date range.
    Useful for "how much did I sell back to the utility this month?"

    Args:
        start_date: YYYY-MM-DD.
        end_date: YYYY-MM-DD. Defaults to today.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return client.get(f"/systems/{sid}/energy_export_lifetime", params=params)


# ---------------------------------------------------------------------------
# Telemetry (intra-day intervals)
# ---------------------------------------------------------------------------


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
    Requires an Enphase battery.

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
def get_grid_import_telemetry(
    start_date: str | None = None,
    granularity: str = "day",
) -> dict[str, Any]:
    """
    Grid-import telemetry at regular intervals.

    Args:
        start_date: YYYY-MM-DD. Defaults to today.
        granularity: '15mins', 'day', or 'week'.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {"granularity": granularity}
    if start_date:
        params["start_at"] = _date_to_unix(start_date)
    return client.get(f"/systems/{sid}/energy_import_telemetry", params=params)


@mcp.tool()
def get_grid_export_telemetry(
    start_date: str | None = None,
    granularity: str = "day",
) -> dict[str, Any]:
    """
    Grid-export telemetry at regular intervals.

    Args:
        start_date: YYYY-MM-DD. Defaults to today.
        granularity: '15mins', 'day', or 'week'.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {"granularity": granularity}
    if start_date:
        params["start_at"] = _date_to_unix(start_date)
    return client.get(f"/systems/{sid}/energy_export_telemetry", params=params)


# ---------------------------------------------------------------------------
# Events & alarms (system health)
# ---------------------------------------------------------------------------


@mcp.tool()
def get_events(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
    """
    System event log (faults, state changes, etc.) within a date range.

    Args:
        start_date: YYYY-MM-DD.
        end_date: YYYY-MM-DD.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return client.get(f"/systems/{sid}/events", params=params)


@mcp.tool()
def get_open_events() -> dict[str, Any]:
    """All currently-open events for the system (unresolved issues)."""
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/open_events")


@mcp.tool()
def get_alarms(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
    """
    System alarms within a date range.

    Args:
        start_date: YYYY-MM-DD.
        end_date: YYYY-MM-DD.
    """
    sid = client.require_system_id()
    params: dict[str, Any] = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return client.get(f"/systems/{sid}/alarms", params=params)


@mcp.tool()
def get_open_alarms() -> dict[str, Any]:
    """All currently-active alarms for the system."""
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/open_alarms")


@mcp.tool()
def get_event_types() -> dict[str, Any]:
    """
    Reference: list of event_type_id values with their descriptions and
    recommended actions. Useful for interpreting get_events / get_alarms.
    """
    return client.get("/systems/event_types")


# ---------------------------------------------------------------------------
# Read-only configuration
# ---------------------------------------------------------------------------


@mcp.tool()
def get_battery_settings() -> dict[str, Any]:
    """
    Read current battery settings (mode, reserve %, schedules).
    Read-only — to change settings, see update_battery_settings (requires
    ENPHASE_ENABLE_WRITES=1).
    """
    sid = client.require_system_id()
    return client.get(f"/systems/config/{sid}/battery_settings")


@mcp.tool()
def get_storm_guard_settings() -> dict[str, Any]:
    """Read current Storm Guard settings."""
    sid = client.require_system_id()
    return client.get(f"/systems/config/{sid}/storm_guard")


@mcp.tool()
def get_grid_status() -> dict[str, Any]:
    """Current grid status (connected / off-grid) for the system."""
    sid = client.require_system_id()
    return client.get(f"/systems/config/{sid}/grid_status")


@mcp.tool()
def get_load_control_settings() -> dict[str, Any]:
    """Read current load-control settings."""
    sid = client.require_system_id()
    return client.get(f"/systems/config/{sid}/load_control")


# ---------------------------------------------------------------------------
# EV charger (Enphase IQ chargers only — not Tesla, not 3rd-party)
# ---------------------------------------------------------------------------


@mcp.tool()
def get_ev_charger_devices() -> dict[str, Any]:
    """
    List Enphase IQ EV chargers on the system. Returns serial numbers
    needed by the other ev_charger tools.
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/ev_charger/devices")


@mcp.tool()
def get_ev_charger_events() -> dict[str, Any]:
    """Recent EV charger events for the system."""
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/ev_charger/events")


@mcp.tool()
def get_ev_charger_lifetime(serial_no: str) -> dict[str, Any]:
    """
    Daily lifetime energy data for an Enphase IQ EV charger.

    Args:
        serial_no: charger serial number (from get_ev_charger_devices).
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/ev_charger/{serial_no}/lifetime")


@mcp.tool()
def get_ev_charger_telemetry(serial_no: str) -> dict[str, Any]:
    """
    Interval energy telemetry for an Enphase IQ EV charger.

    Args:
        serial_no: charger serial number (from get_ev_charger_devices).
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/ev_charger/{serial_no}/telemetry")


@mcp.tool()
def get_ev_charger_sessions(serial_no: str) -> dict[str, Any]:
    """
    Charging session history for an Enphase IQ EV charger.

    Args:
        serial_no: charger serial number (from get_ev_charger_devices).
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/ev_charger/{serial_no}/sessions")


@mcp.tool()
def get_ev_charger_schedules(serial_no: str) -> dict[str, Any]:
    """
    Configured charging schedules for an Enphase IQ EV charger.

    Args:
        serial_no: charger serial number (from get_ev_charger_devices).
    """
    sid = client.require_system_id()
    return client.get(f"/systems/{sid}/ev_charger/{serial_no}/schedules")


# ---------------------------------------------------------------------------
# Write operations (opt-in via ENPHASE_ENABLE_WRITES=1)
# ---------------------------------------------------------------------------

if WRITES_ENABLED:

    @mcp.tool()
    def update_battery_settings(settings: dict[str, Any]) -> dict[str, Any]:
        """
        ⚠️ WRITES PHYSICAL CONFIGURATION ⚠️

        Update battery settings (mode, reserve %, schedules). Changes take
        effect immediately and are not auto-reverted. Always call
        get_battery_settings first to see the current state and pass back
        a complete settings object.

        Args:
            settings: full battery settings object as returned by
                get_battery_settings. See Enphase API docs for the schema.
        """
        sid = client.require_system_id()
        return client.put(f"/systems/config/{sid}/battery_settings", json_body=settings)

    @mcp.tool()
    def start_ev_charging(serial_no: str) -> dict[str, Any]:
        """
        ⚠️ STARTS PHYSICAL EV CHARGING ⚠️

        Tell an Enphase IQ EV charger to start charging immediately.
        Note: Enphase docs mark this endpoint as illustrative and route
        production access through the partner VPP API.

        Args:
            serial_no: charger serial number.
        """
        sid = client.require_system_id()
        return client.post(f"/systems/{sid}/ev_charger/{serial_no}/start_charging")

    @mcp.tool()
    def stop_ev_charging(serial_no: str) -> dict[str, Any]:
        """
        ⚠️ STOPS PHYSICAL EV CHARGING ⚠️

        Tell an Enphase IQ EV charger to stop charging immediately.

        Args:
            serial_no: charger serial number.
        """
        sid = client.require_system_id()
        return client.post(f"/systems/{sid}/ev_charger/{serial_no}/stop_charging")


if __name__ == "__main__":
    mcp.run()
