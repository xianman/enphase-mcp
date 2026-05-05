"""
Refresh-token keepalive: calls /systems once so the Enphase OAuth
refresh token (which expires after ~1 week of inactivity) stays alive.

Intended to run on a LaunchAgent schedule. Any 401 triggers an automatic
refresh inside EnphaseClient, which writes a new tokens.json — that
refresh is what resets the inactivity clock.
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

from enphase_client import EnphaseClient  # noqa: E402

LOG = ROOT / "keepalive.log"


def main() -> int:
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        client = EnphaseClient()
        result = client.get("/systems")
        count = result.get("total", "?")
        line = f"{ts}  ok  systems={count}\n"
        rc = 0
    except Exception as e:
        line = f"{ts}  ERR {type(e).__name__}: {e}\n"
        rc = 1
    with LOG.open("a") as f:
        f.write(line)
    print(line, end="")
    return rc


if __name__ == "__main__":
    sys.exit(main())
