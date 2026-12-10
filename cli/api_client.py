"""
API client for the technician CLI.

Thin wrapper around `requests` that:
  - remembers the base URL
  - attaches the stored JWT access token
  - transparently refreshes expired tokens
  - normalises errors into ApiError (so commands stay declarative)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

import requests

# Token store: outside the repo, per-user, chmod 600
TOKEN_DIR = Path(os.environ.get("IT_MONITOR_HOME", Path.home() / ".it-monitor-pro"))
TOKEN_FILE = TOKEN_DIR / "token.json"

DEFAULT_BASE_URL = os.environ.get("IT_MONITOR_URL", "http://127.0.0.1:5000")

REQUEST_TIMEOUT = 15  # seconds


class ApiError(Exception):
    """Raised for any API failure the CLI cannot recover from."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


# ============================================================
# TOKEN STORAGE
# ============================================================

def save_tokens(base_url: str, access_token: str, refresh_token: str) -> None:
    """Persist tokens with owner-only permissions."""
    TOKEN_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps({
        "base_url": base_url,
        "access_token": access_token,
        "refresh_token": refresh_token,
    }, indent=2))
    try:
        TOKEN_FILE.chmod(0o600)
    except OSError:
        pass  # non-POSIX filesystem


def load_tokens() -> Optional[dict]:
    """Return the stored token dict, or None if not logged in."""
    if not TOKEN_FILE.exists():
        return None
    try:
        return json.loads(TOKEN_FILE.read_text())
    except (json.JSONDecodeError, OSError):
        return None


def clear_tokens() -> None:
    """Remove stored credentials (logout)."""
    if TOKEN_FILE.exists():
        TOKEN_FILE.unlink()


# ============================================================
# CLIENT
# ============================================================

class ApiClient:
    """Authenticated HTTP client for the IT Monitor Pro REST API."""

    def __init__(self, base_url: Optional[str] = None, token_data: Optional[dict] = None):
        stored = token_data if token_data is not None else load_tokens() or {}
        self.base_url = (base_url or stored.get("base_url") or DEFAULT_BASE_URL).rstrip("/")
        self.access_token: Optional[str] = stored.get("access_token")
        self.refresh_token: Optional[str] = stored.get("refresh_token")
        self.session = requests.Session()

    # --- low level -------------------------------------------------

    def _headers(self) -> dict:
        headers = {"Accept": "application/json"}
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        return headers

    def request(self, method: str, path: str, **kwargs) -> Any:
        """Issue a request; auto-refresh the token once on 401."""
        url = f"{self.base_url}{path}"
        kwargs.setdefault("timeout", REQUEST_TIMEOUT)

        try:
            res = self.session.request(method, url, headers=self._headers(), **kwargs)
        except requests.ConnectionError:
            raise ApiError(
                f"Cannot reach the API at {self.base_url}. "
                "Is the server running? (flask --app app.py run)"
            )
        except requests.Timeout:
            raise ApiError(f"Request to {url} timed out.")

        # Try one silent refresh when the access token expired
        if res.status_code == 401 and self.refresh_token:
            if self._refresh():
                res = self.session.request(
                    method, url, headers=self._headers(), **kwargs
                )

        if res.status_code >= 400:
            message = self._error_message(res)
            raise ApiError(message, status_code=res.status_code)

        if not res.content:
            return {}
        return res.json()

    @staticmethod
    def _error_message(res: requests.Response) -> str:
        try:
            body = res.json()
            return body.get("message") or body.get("error") or str(body)
        except ValueError:
            return f"HTTP {res.status_code}: {res.reason}"

    def _refresh(self) -> bool:
        """Exchange the refresh token for a new access token."""
        try:
            res = self.session.post(
                f"{self.base_url}/api/v1/auth/refresh",
                headers={"Authorization": f"Bearer {self.refresh_token}"},
                timeout=REQUEST_TIMEOUT,
            )
            if res.status_code != 200:
                return False
            self.access_token = res.json()["access_token"]
            # persist the rotated access token
            save_tokens(self.base_url, self.access_token, self.refresh_token)
            return True
        except (requests.RequestException, KeyError, ValueError):
            return False

    # --- auth -------------------------------------------------------

    def login(self, email: str, password: str) -> dict:
        """Authenticate and persist tokens. Returns the user dict."""
        res = self.session.post(
            f"{self.base_url}/api/v1/auth/login",
            json={"email": email, "password": password},
            headers={"Content-Type": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
        if res.status_code != 200:
            raise ApiError(self._error_message(res), status_code=res.status_code)

        data = res.json()
        self.access_token = data["access_token"]
        self.refresh_token = data.get("refresh_token", "")
        save_tokens(self.base_url, self.access_token, self.refresh_token)
        return data.get("user", {})

    # --- convenience verbs ------------------------------------------

    def get(self, path: str, params: Optional[dict] = None) -> Any:
        return self.request("GET", path, params=params)

    def post(self, path: str, payload: Optional[dict] = None) -> Any:
        return self.request("POST", path, json=payload or {})

    def patch(self, path: str, payload: dict) -> Any:
        return self.request("PATCH", path, json=payload)

    def delete(self, path: str) -> Any:
        return self.request("DELETE", path)
