from ipaddress import ip_address
from typing import Any
from urllib.parse import urlsplit

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class ApiClient(IAccountDataSource, IAuthorizationSource):
    REQUEST_TIMEOUT_SECONDS = 10

    def __init__(self, url: str) -> None:
        self.connection_uri = self._validate_url(url).rstrip("/")

    def withdraw(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "/account/withdraw", login=login, session=session, amount=balance
        )

    def deposit(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "/account/deposit", login=login, session=session, amount=balance
        )

    def get_balance(self, login: str, session: int) -> OperationResponse:
        return self._post("/account/balance", login=login, session=session)

    def register(self, login: str, password: str) -> OperationResponse:
        return self._post("/register", login=login, password=password)

    def login(self, login: str, password: str) -> OperationResponse:
        return self._post("/login", login=login, password=password)

    def logout(self, login: str, active_session: int) -> OperationResponse:
        return self._post("/account/logout", login=login, session=active_session)

    def ping(self, host: str, retry_count: int) -> bool:
        attempts = max(1, retry_count + 1)
        url = self._ping_url(host)
        for _ in range(attempts):
            try:
                if requests.get(url, timeout=self.REQUEST_TIMEOUT_SECONDS).ok:
                    return True
            except requests.RequestException:
                continue
        return False

    def _post(self, path: str, **payload: Any) -> OperationResponse:
        try:
            response = requests.post(
                f"{self.connection_uri}{path}",
                json=payload,
                timeout=self.REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return OperationResponse.from_string(response.text)
        except requests.ConnectionError as error:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(error))
        except requests.RequestException as error:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(error))
        except ValueError as error:
            return OperationResponse(OperationResponse.INCORRECT_RESPONSE, str(error))

    @staticmethod
    def _ping_url(host: str) -> str:
        """Return a permitted status URL, defaulting an unschemed host to HTTPS."""
        parts = urlsplit(host)
        url = host if parts.scheme else f"https://{host}"
        return ApiClient._validate_url(url)

    @staticmethod
    def _validate_url(url: str) -> str:
        """Allow HTTPS endpoints and HTTP only for a loopback test server."""
        parts = urlsplit(url)
        if parts.scheme == "https" and parts.hostname and not parts.username:
            return url
        if (
            parts.scheme == "http"
            and parts.hostname
            and not parts.username
            and ApiClient._is_loopback_host(parts.hostname)
        ):
            return url
        raise ValueError("API URLs must use HTTPS, except HTTP loopback test servers")

    @staticmethod
    def _is_loopback_host(hostname: str) -> bool:
        if hostname.lower() == "localhost":
            return True
        try:
            return ip_address(hostname).is_loopback
        except ValueError:
            return False
