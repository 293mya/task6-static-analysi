from typing import Any
from urllib.parse import urlsplit

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class ApiClient(IAccountDataSource, IAuthorizationSource):
    REQUEST_TIMEOUT_SECONDS = 10

    def __init__(self, url: str) -> None:
        self.connection_uri = url.rstrip("/")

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
        """Use HTTPS unless the caller explicitly supplies an HTTP(S) URL."""
        parts = urlsplit(host)
        return host if parts.scheme in {"http", "https"} else f"https://{host}"
