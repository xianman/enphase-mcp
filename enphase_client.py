"""
Enphase API v4 client with automatic token refresh on 401.
"""

import json
import os
from base64 import b64encode
from pathlib import Path
from typing import Any

import httpx

API_BASE = "https://api.enphaseenergy.com/api/v4"
TOKEN_URL = "https://api.enphaseenergy.com/oauth/token"
TOKENS_FILE = Path(__file__).parent / "tokens.json"


class EnphaseClient:
    def __init__(self) -> None:
        self.api_key = os.environ["ENPHASE_API_KEY"]
        self.client_id = os.environ["ENPHASE_CLIENT_ID"]
        self.client_secret = os.environ["ENPHASE_CLIENT_SECRET"]
        self.system_id = os.environ.get("ENPHASE_SYSTEM_ID", "")
        self._tokens = self._load_tokens()

    def _load_tokens(self) -> dict[str, Any]:
        if not TOKENS_FILE.exists():
            raise RuntimeError(
                f"No tokens found at {TOKENS_FILE}. Run auth_setup.py first."
            )
        return json.loads(TOKENS_FILE.read_text())

    def _save_tokens(self) -> None:
        TOKENS_FILE.write_text(json.dumps(self._tokens, indent=2))

    def _refresh_tokens(self) -> None:
        credentials = b64encode(
            f"{self.client_id}:{self.client_secret}".encode()
        ).decode()
        response = httpx.post(
            TOKEN_URL,
            params={
                "grant_type": "refresh_token",
                "refresh_token": self._tokens["refresh_token"],
            },
            headers={"Authorization": f"Basic {credentials}"},
            timeout=30.0,
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"Token refresh failed ({response.status_code}): {response.text}\n"
                "Re-run auth_setup.py to generate fresh tokens."
            )
        self._tokens = response.json()
        self._save_tokens()

    def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        params = {"key": self.api_key, **(params or {})}
        url = f"{API_BASE}{path}"

        for attempt in range(2):
            response = httpx.request(
                method,
                url,
                params=params,
                json=json_body,
                headers={"Authorization": f"Bearer {self._tokens['access_token']}"},
                timeout=30.0,
            )
            if response.status_code == 401 and attempt == 0:
                self._refresh_tokens()
                continue
            response.raise_for_status()
            if not response.content:
                return {}
            return response.json()

        raise RuntimeError("Unreachable")

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._request("GET", path, params=params)

    def put(
        self,
        path: str,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._request("PUT", path, params=params, json_body=json_body)

    def post(
        self,
        path: str,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._request("POST", path, params=params, json_body=json_body)

    def require_system_id(self) -> str:
        if not self.system_id:
            raise RuntimeError(
                "ENPHASE_SYSTEM_ID not set in .env. "
                "Call get_systems() to discover yours, then add it."
            )
        return self.system_id
