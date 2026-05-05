# Enphase Solar MCP Server (Read-Only)

A minimal MCP server connecting Claude Desktop to the official **Enphase Developer API v4** for read-only stats queries. No password scraping, no battery control — clean OAuth 2.0 access to your own system data.

## What you get

Seven tools exposed to Claude:

| Tool | Description |
|------|-------------|
| `get_systems` | List all systems on your developer account |
| `get_system_summary` | Current snapshot: power, today's totals, status, last report |
| `get_lifetime_production` | Daily production totals across a date range |
| `get_production_telemetry` | Granular production data (15-min, day, or week) |
| `get_consumption_telemetry` | Granular consumption data |
| `get_battery_telemetry` | Battery state of charge and charge/discharge over time |
| `get_devices` | All microinverters/batteries/meters with lifetime production |

## Prerequisites

- Python 3.11+
- An Enphase Enlighten account with your system
- An Enphase Developer account at https://developer-v4.enphase.com (free Watt plan is enough — 1,000 calls/month)

## Setup

### 1. Register a developer app

1. Sign up at https://developer-v4.enphase.com
2. Subscribe to the **Watt** plan (free)
3. Create a new application
4. Set the **Redirect URI** to `https://api.enphaseenergy.com/oauth/redirect_uri` (default)
5. Note your **API Key**, **Client ID**, and **Client Secret**

### 2. Find your System ID

Log in at https://enlighten.enphaseenergy.com — your system ID is in the URL:
`https://enlighten.enphaseenergy.com/web/{SYSTEM_ID}/today`

(If you don't know it yet, leave it blank in `.env` and use `get_systems` once the server is running to discover it.)

### 3. Install

```bash
cd enphase-mcp
python3 -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Configure credentials

```bash
cp .env.example .env
# Edit .env and fill in API key, client ID, client secret, system ID
```

### 5. Run the one-time auth flow

```bash
python auth_setup.py
```

The script prints an authorization URL. Open it in your browser, approve access for your own system, and you'll be redirected to a URL containing `?code=XXXXX`. Paste that code back into the terminal.

This creates `tokens.json` with your access and refresh tokens. From there, the client auto-refreshes on every API call.

### 6. Connect to Claude Desktop

Edit `claude_desktop_config.json`:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "enphase": {
      "command": "/absolute/path/to/enphase-mcp/.venv/bin/python",
      "args": ["/absolute/path/to/enphase-mcp/server.py"]
    }
  }
}
```

Restart Claude Desktop. You should see a tools indicator in the chat input — and you can ask things like *"how much did we produce today vs. yesterday?"* or *"what was our peak production day this month?"*.

## Token refresh behavior

- Access tokens last 1 hour
- Refresh tokens last ~1 week of inactivity — any API call resets the timer
- If refresh fails, re-run `python auth_setup.py`

### Optional: automated keepalive

If you don't query Enphase weekly, you can run `keepalive.py` on a schedule to keep the refresh token alive. It calls `/systems` once and logs to `keepalive.log`. On macOS, drop a LaunchAgent at `~/Library/LaunchAgents/com.enphase-mcp.keepalive.plist` pointing at the venv's Python and `keepalive.py`, with `StartInterval` set to 259200 (3 days) — that gives ~4 days of slack inside the 7-day inactivity window. Load it with `launchctl bootstrap gui/$(id -u) <plist>`.

## Adding more endpoints

The Enphase v4 API has more endpoints than the seven wrapped here (rgm_stats, inverters_summary, tariff config, etc.). To add one, drop a new method into `server.py` following the existing pattern:

```python
@mcp.tool()
def my_new_tool(some_param: str) -> dict:
    """What this returns."""
    return client.get(f"/systems/{client.system_id}/some_endpoint", params={"x": some_param})
```

Reference: https://developer-v4.enphase.com/docs

## Troubleshooting

**401 on certain endpoints:** Some endpoints aren't available on the free Watt plan. Basic summary, lifetime, and devices should always work. Telemetry sometimes requires Kilowatt.

**"No tokens found":** Run `python auth_setup.py`.

**Claude doesn't see the tools:** Check the Claude Desktop logs at `~/Library/Logs/Claude/` (macOS) or `%APPDATA%\Claude\logs\` (Windows). Most issues are absolute-path problems in `claude_desktop_config.json`.
