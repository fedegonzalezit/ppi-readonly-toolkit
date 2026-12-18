"""Strict READ-ONLY client for Portfolio Personal Inversiones (PPI) API 1.0.

Security guarantee:
- Only POST to LoginApi / RefreshToken is permitted (for JWT authentication).
- Only GET requests matching an explicit read-only allowlist are permitted.
- PUT, PATCH, DELETE, and all Order/Transfer/BankAccount mutation endpoints
  are permanently blocked at the transport layer with PermissionError.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv

PROD_BASE_URL = "https://clientapi.portfoliopersonal.com/api/"
SANDBOX_BASE_URL = "https://clientapisbx.portfoliopersonal.com/api/"

DEFAULT_AUTHORIZED_CLIENT = "API_CLI_PYTHON"
DEFAULT_PROD_CLIENT_KEY = "pp19PythonApp12"
DEFAULT_SANDBOX_CLIENT_KEY = "ppPYTHONSb"

# Hardcoded allowlists: nothing outside these paths can ever be called.
ALLOWED_POST_PATHS: frozenset[str] = frozenset(
    {
        "1.0/Account/LoginApi",
        "1.0/Account/RefreshToken",
    }
)

ALLOWED_GET_PREFIXES: tuple[str, ...] = (
    "1.0/Account/Accounts",
    "1.0/Account/AvailableBalance",
    "1.0/Account/BalancesAndPositions",
    "1.0/Account/Movements",
    "1.0/Account/InvestingProfile",
    "1.0/Order/ActiveOrders",
    "1.0/Order/Orders",
    "1.0/Order/Detail",
    "1.0/MarketData/Current",
    "1.0/MarketData/Book",
    "1.0/MarketData/Intraday",
    "1.0/MarketData/Search",
    "1.0/MarketData/SearchInstrument",
    "1.0/Configuration/",
)


class ReadOnlyViolationError(PermissionError):
    """Raised whenever any write/mutation HTTP call is attempted."""


class PPIApiError(RuntimeError):
    """Raised when PPI returns a non-200 response."""

    def __init__(self, status_code: int, detail: Any) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"PPI API error ({status_code}): {detail}")


class PPIReadOnlyClient:
    """Strictly read-only HTTP client for PPI API 1.0."""

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        *,
        account_number: str | None = None,
        sandbox: bool | None = None,
        authorized_client: str | None = None,
        client_key: str | None = None,
        timeout: float = 20.0,
        env_path: str | Path | None = None,
    ) -> None:
        if env_path is not None:
            load_dotenv(env_path, override=False)
        else:
            default_env = Path(__file__).resolve().parent / ".env"
            if default_env.exists():
                load_dotenv(default_env, override=False)

        self.sandbox = (
            sandbox
            if sandbox is not None
            else os.getenv("PPI_SANDBOX", "false").strip().lower() in {"1", "true", "yes"}
        )
        self.api_key = (api_key or os.getenv("PPI_API_KEY", "")).strip()
        self.api_secret = (api_secret or os.getenv("PPI_API_SECRET", "")).strip()
        self.default_account_number = (
            account_number or os.getenv("PPI_ACCOUNT_NUMBER", "")
        ).strip() or None

        self.authorized_client = (
            authorized_client
            or os.getenv("PPI_AUTHORIZED_CLIENT", DEFAULT_AUTHORIZED_CLIENT)
        ).strip()
        default_ck = DEFAULT_SANDBOX_CLIENT_KEY if self.sandbox else DEFAULT_PROD_CLIENT_KEY
        self.client_key = (client_key or os.getenv("PPI_CLIENT_KEY", default_ck)).strip()

        self.base_url = SANDBOX_BASE_URL if self.sandbox else PROD_BASE_URL
        self._timeout = timeout
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._token_expires_at: datetime | None = None
        self._cached_account_number: str | None = self.default_account_number

    @staticmethod
    def _enforce_readonly(method: str, path: str) -> None:
        method_up = method.upper().strip()
        clean_path = path.lstrip("/").split("?", 1)[0]

        if method_up == "POST":
            if clean_path not in ALLOWED_POST_PATHS:
                raise ReadOnlyViolationError(
                    f"BLOCKED: POST '{clean_path}' is forbidden in READ-ONLY mode."
                )
            return

        if method_up == "GET":
            if not any(
                clean_path == prefix or clean_path.startswith(prefix)
                for prefix in ALLOWED_GET_PREFIXES
            ):
                raise ReadOnlyViolationError(
                    f"BLOCKED: GET '{clean_path}' is not in the read-only allowlist."
                )
            return

        raise ReadOnlyViolationError(
            f"BLOCKED: HTTP method '{method_up}' is forbidden in READ-ONLY mode."
        )

    def _base_headers(self) -> dict[str, str]:
        headers = {
            "AuthorizedClient": self.authorized_client,
            "ClientKey": self.client_key,
            "Accept": "application/json",
            "User-Agent": "PPI-ReadOnly-Toolkit/1.0",
        }
        if self._access_token:
            headers["Authorization"] = f"Bearer {self._access_token}"
        return headers

    def _raw_request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        self._enforce_readonly(method, path)

        headers = self._base_headers()
        if extra_headers:
            headers.update(extra_headers)
        if json_body is not None:
            headers["Content-Type"] = "application/json"

        url = self.base_url + path.lstrip("/")
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.request(
                method=method.upper(),
                url=url,
                params=params,
                json=json_body,
                headers=headers,
            )

        if resp.status_code != 200:
            try:
                detail: Any = resp.json()
            except Exception:
                detail = resp.text
            raise PPIApiError(resp.status_code, detail)

        if not resp.content:
            return None
        return resp.json()

    def login(self) -> dict[str, Any]:
        """Authenticate with PPI API keys and store JWT tokens in memory."""
        if not self.api_key or not self.api_secret:
            raise ValueError(
                "Faltan credenciales de PPI. Configurá PPI_API_KEY y PPI_API_SECRET en el archivo .env"
            )

        data = self._raw_request(
            "POST",
            "1.0/Account/LoginApi",
            extra_headers={
                "ApiKey": self.api_key,
                "ApiSecret": self.api_secret,
            },
        )
        self._access_token = data.get("accessToken")
        self._refresh_token = data.get("refreshToken")
        exp_raw = data.get("expirationDate")
        self._token_expires_at = self._parse_expiration(exp_raw)
        return {
            "authenticated": bool(self._access_token),
            "expirationDate": exp_raw,
            "sandbox": self.sandbox,
        }

    def refresh_session(self) -> None:
        """Refresh JWT token using RefreshToken; falls back to fresh login."""
        if not self._refresh_token:
            self.login()
            return
        try:
            data = self._raw_request(
                "POST",
                "1.0/Account/RefreshToken",
                json_body={"refreshToken": self._refresh_token},
            )
            self._access_token = data.get("accessToken")
            self._refresh_token = data.get("refreshToken")
            self._token_expires_at = self._parse_expiration(data.get("expirationDate"))
        except Exception:
            self._access_token = None
            self._refresh_token = None
            self.login()

    @staticmethod
    def _parse_expiration(exp_raw: str | None) -> datetime | None:
        if not exp_raw:
            return None
        try:
            dt = datetime.fromisoformat(exp_raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            return datetime.now(timezone.utc) + timedelta(minutes=15)

    def _ensure_authenticated(self) -> None:
        if not self._access_token:
            self.login()
            return
        if self._token_expires_at and datetime.now(timezone.utc) >= (
            self._token_expires_at - timedelta(seconds=60)
        ):
            self.refresh_session()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        self._ensure_authenticated()
        try:
            return self._raw_request("GET", path, params=params)
        except PPIApiError as exc:
            if exc.status_code == 401:
                self.refresh_session()
                return self._raw_request("GET", path, params=params)
            raise

    def resolve_account_number(self, account_number: str | None = None) -> str:
        if account_number:
            return account_number.strip()
        if self._cached_account_number:
            return self._cached_account_number
        accounts = self.get_accounts()
        if not accounts:
            raise RuntimeError("No se encontraron cuentas asociadas a estas credenciales de PPI.")
        first = accounts[0]
        acc = first["accountNumber"] if isinstance(first, dict) else str(first)
        self._cached_account_number = str(acc)
        return self._cached_account_number

    # ------------------------------------------------------------------
    # Read-only Account endpoints
    # ------------------------------------------------------------------

    def get_accounts(self) -> list[dict[str, Any]]:
        return self._get("1.0/Account/Accounts")

    def get_available_balance(self, account_number: str | None = None) -> list[dict[str, Any]]:
        acc = self.resolve_account_number(account_number)
        return self._get("1.0/Account/AvailableBalance", params={"accountNumber": acc})

    def get_balances_and_positions(self, account_number: str | None = None) -> dict[str, Any]:
        acc = self.resolve_account_number(account_number)
        return self._get("1.0/Account/BalancesAndPositions", params={"accountNumber": acc})

    def get_movements(
        self,
        *,
        date_from: str | None = None,
        date_to: str | None = None,
        ticker: str | None = None,
        account_number: str | None = None,
    ) -> list[dict[str, Any]]:
        acc = self.resolve_account_number(account_number)
        now = datetime.now()
        d_from = date_from or (now - timedelta(days=30)).strftime("%Y-%m-%d")
        d_to = date_to or now.strftime("%Y-%m-%d")
        params: dict[str, Any] = {
            "accountNumber": acc,
            "dateFrom": d_from,
            "dateTo": d_to,
        }
        if ticker:
            params["ticker"] = ticker.upper().strip()
        return self._get("1.0/Account/Movements", params=params)

    # ------------------------------------------------------------------
    # Read-only Order history/status endpoints (NO placement/cancel)
    # ------------------------------------------------------------------

    def get_active_orders(self, account_number: str | None = None) -> list[dict[str, Any]]:
        acc = self.resolve_account_number(account_number)
        return self._get("1.0/Order/ActiveOrders", params={"accountNumber": acc})

    def get_orders_history(
        self,
        *,
        date_from: str | None = None,
        date_to: str | None = None,
        account_number: str | None = None,
    ) -> list[dict[str, Any]]:
        acc = self.resolve_account_number(account_number)
        now = datetime.now()
        d_from = date_from or (now - timedelta(days=14)).strftime("%Y-%m-%d")
        d_to = date_to or now.strftime("%Y-%m-%d")
        return self._get(
            "1.0/Order/Orders",
            params={"accountNumber": acc, "dateFrom": d_from, "dateTo": d_to},
        )

    # ------------------------------------------------------------------
    # Read-only Market Data & Configuration endpoints
    # ------------------------------------------------------------------

    def get_current_market_data(
        self,
        ticker: str,
        instrument_type: str = "CEDEARS",
        settlement: str = "A-24HS",
    ) -> dict[str, Any]:
        return self._get(
            "1.0/MarketData/Current",
            params={
                "ticker": ticker.upper().strip(),
                "type": instrument_type,
                "settlement": settlement,
            },
        )

    def get_book(
        self,
        ticker: str,
        instrument_type: str = "CEDEARS",
        settlement: str = "A-24HS",
    ) -> dict[str, Any]:
        return self._get(
            "1.0/MarketData/Book",
            params={
                "ticker": ticker.upper().strip(),
                "type": instrument_type,
                "settlement": settlement,
            },
        )

    def search_instrument(
        self,
        ticker: str = "",
        name: str = "",
        market: str = "",
        instrument_type: str = "",
    ) -> list[dict[str, Any]]:
        return self._get(
            "1.0/MarketData/SearchInstrument",
            params={
                "ticker": ticker,
                "name": name,
                "market": market,
                "type": instrument_type,
            },
        )

    def get_historical_market_data(
        self,
        ticker: str,
        instrument_type: str = "CEDEARS",
        settlement: str = "A-24HS",
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[dict[str, Any]]:
        now = datetime.now()
        d_from = date_from or (now - timedelta(days=30)).strftime("%Y-%m-%d")
        d_to = date_to or now.strftime("%Y-%m-%d")
        return self._get(
            "1.0/MarketData/Search",
            params={
                "ticker": ticker.upper().strip(),
                "type": instrument_type,
                "dateFrom": d_from,
                "dateTo": d_to,
                "settlement": settlement,
            },
        )

    def get_holidays_status(self) -> dict[str, Any]:
        local = self._get("1.0/Configuration/IsLocalHoliday")
        usa = self._get("1.0/Configuration/IsUSAHoliday")
        return {"isLocalHoliday": local, "isUSAHoliday": usa}
