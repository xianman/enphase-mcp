"""
One-time OAuth setup for Enphase API v4.

Walks through the authorization code flow and saves tokens to tokens.json.
Re-run this if your refresh token expires (after ~1 week of non-use).
"""

import json
import os
import sys
from base64 import b64encode
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

CLIENT_ID = os.getenv("ENPHASE_CLIENT_ID")
CLIENT_SECRET = os.getenv("ENPHASE_CLIENT_SECRET")
REDIRECT_URI = "https://api.enphaseenergy.com/oauth/redirect_uri"
TOKENS_FILE = Path(__file__).parent / "tokens.json"


def main() -> None:
    if not CLIENT_ID or not CLIENT_SECRET:
        print("ERROR: ENPHASE_CLIENT_ID and ENPHASE_CLIENT_SECRET must be set in .env")
        sys.exit(1)

    auth_url = (
        "https://api.enphaseenergy.com/oauth/authorize"
        f"?response_type=code&client_id={CLIENT_ID}&redirect_uri={REDIRECT_URI}"
    )

    print("=" * 70)
    print("Enphase OAuth Setup")
    print("=" * 70)
    print()
    print("1. Open this URL in your browser:")
    print()
    print(f"   {auth_url}")
    print()
    print("2. Log in to Enphase and approve access to your own system.")
    print("3. You'll be redirected to a URL like:")
    print(f"   {REDIRECT_URI}?code=XXXXXXXXXX")
    print()
    print("4. Copy the value of `code` from that URL and paste below.")
    print()

    auth_code = input("Authorization code: ").strip()
    if not auth_code:
        print("No code provided. Aborting.")
        sys.exit(1)

    # Exchange auth code for tokens
    credentials = b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    response = httpx.post(
        "https://api.enphaseenergy.com/oauth/token",
        params={
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI,
            "code": auth_code,
        },
        headers={"Authorization": f"Basic {credentials}"},
        timeout=30.0,
    )

    if response.status_code != 200:
        print(f"\nERROR: Token exchange failed ({response.status_code})")
        print(response.text)
        sys.exit(1)

    tokens = response.json()
    TOKENS_FILE.write_text(json.dumps(tokens, indent=2))
    print(f"\nSuccess. Tokens saved to {TOKENS_FILE}")
    print("You can now connect via Claude Desktop or run server.py directly.")


if __name__ == "__main__":
    main()
