"""Small server-side client for Enable Banking's account-information API."""

import base64
import time
from urllib.parse import urlparse

from django.conf import settings

API_BASE_URL = "https://api.enablebanking.com"


class EnableBankingError(Exception):
    """A safe-to-display Enable Banking integration error."""

    def __init__(self, message, *, retryable=False):
        super().__init__(message)
        # True when the same request may work later, such as after a timeout.
        self.retryable = retryable


def is_configured():
    return bool(
        settings.ENABLE_BANKING_APP_ID
        and settings.ENABLE_BANKING_PRIVATE_KEY_B64
        and settings.ENABLE_BANKING_REDIRECT_URL
    )


def _private_key():
    if not is_configured():
        raise EnableBankingError(
            "Bank sandbox is not configured yet. Add the Enable Banking values to .env."
        )
    try:
        return base64.b64decode(
            settings.ENABLE_BANKING_PRIVATE_KEY_B64, validate=True
        )
    except (ValueError, TypeError) as exc:
        raise EnableBankingError(
            "The Enable Banking private key setting is not valid base64."
        ) from exc


def _headers():
    try:
        import jwt
    except ImportError as exc:
        raise EnableBankingError(
            "Install the updated project requirements before using bank connections."
        ) from exc

    now = int(time.time())
    token = jwt.encode(
        {
            "iss": "enablebanking.com",
            "aud": "api.enablebanking.com",
            "iat": now,
            "exp": now + 3600,
        },
        _private_key(),
        algorithm="RS256",
        headers={"kid": settings.ENABLE_BANKING_APP_ID},
    )
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


def _request(method, path, *, params=None, body=None):
    try:
        import requests
    except ImportError as exc:
        raise EnableBankingError(
            "Install the updated project requirements before using bank connections."
        ) from exc

    try:
        response = requests.request(
            method,
            f"{API_BASE_URL}{path}",
            headers=_headers(),
            params=params,
            json=body,
            timeout=(5, 25),
        )
        response.raise_for_status()
        return response.json() if response.content else {}
    except requests.Timeout as exc:
        raise EnableBankingError(
            "Enable Banking did not respond in time.", retryable=True
        ) from exc
    except requests.HTTPError as exc:
        status = exc.response.status_code
        if status == 429 or status >= 500:
            raise EnableBankingError(
                f"Enable Banking is temporarily unavailable (HTTP {status}).",
                retryable=True,
            ) from exc
        raise EnableBankingError(
            f"Enable Banking rejected the request (HTTP {status}). Check the sandbox app settings."
        ) from exc
    except (requests.RequestException, ValueError) as exc:
        raise EnableBankingError(
            "Could not read a response from Enable Banking.", retryable=True
        ) from exc


def list_aspsps(country):
    result = _request("GET", "/aspsps", params={"country": country})
    return result.get("aspsps", [])


def start_authorization(*, bank_name, country, state):
    from datetime import datetime, timedelta, timezone

    valid_until = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    result = _request(
        "POST",
        "/auth",
        body={
            "access": {"valid_until": valid_until},
            "aspsp": {"name": bank_name, "country": country},
            "state": state,
            "redirect_url": settings.ENABLE_BANKING_REDIRECT_URL,
            "psu_type": "personal",
        },
    )
    url = result.get("url")
    parsed_url = urlparse(url or "")
    if parsed_url.scheme != "https" or not parsed_url.hostname:
        raise EnableBankingError("Enable Banking did not return an authorization link.")
    return url


def create_session(code):
    return _request("POST", "/sessions", body={"code": code})


def fetch_transactions(account_uid):
    """Fetch a bounded number of pages to avoid unbounded API loops."""
    from urllib.parse import quote

    encoded_uid = quote(account_uid, safe="")
    rows = []
    continuation_key = None
    for _ in range(50):
        params = {"continuation_key": continuation_key} if continuation_key else None
        result = _request(
            "GET",
            f"/accounts/{encoded_uid}/transactions",
            params=params,
        )
        rows.extend(result.get("transactions") or [])
        continuation_key = result.get("continuation_key")
        if not continuation_key:
            break
    return rows


def delete_session(session_id):
    from urllib.parse import quote

    return _request("DELETE", f"/sessions/{quote(session_id, safe='')}")
