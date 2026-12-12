from collections import deque
from threading import Condition, Lock
from typing import Deque, Dict, Optional, Set

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse


class AccountManager:
    def __init__(
        self, auth_source: IAuthorizationSource, data_source: IAccountDataSource
    ) -> None:
        if auth_source is None or data_source is None:
            raise OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source
        self.exceptions_list: Deque[OperationException] = deque()
        self.active_accounts: Dict[str, Account] = {}
        self.accounts_lock = Condition(Lock())
        self.authentication_in_progress: Set[str] = set()
        self.exceptions_lock = Lock()

    @staticmethod
    def get_encoded_password(password: str) -> Optional[str]:
        return f"encoded_{password}" if password else None

    def register(self, login: str, password: str) -> Optional[Account]:
        return self._authenticate("register", login, password)

    def login(self, login: str, password: str) -> Optional[Account]:
        return self._authenticate("login", login, password)

    def _authenticate(
        self, method: str, login: str, password: str
    ) -> Optional[Account]:
        if not login or not password:
            self.register_exception(
                OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
            )
            return None
        with self.accounts_lock:
            while login in self.authentication_in_progress:
                self.accounts_lock.wait()
            if login in self.active_accounts:
                session = self.active_accounts[login].get_active_session()
                self.register_exception(
                    OperationException(
                        OperationResponse(OperationResponse.ALREADY_LOGGED, session)
                    )
                )
                return None
            self.authentication_in_progress.add(login)
        # The remote call must not hold accounts_lock: a slow server must not
        # block unrelated reads, logouts, or exception reporting.
        try:
            response = getattr(self.server_auth_data, method)(
                login, self.get_encoded_password(password)
            )
            result = self._account_from_response(login, response)
            with self.accounts_lock:
                if result is not None:
                    self.active_accounts[login] = result
                else:
                    self.register_exception(OperationException(response))
                return result
        finally:
            with self.accounts_lock:
                self.authentication_in_progress.remove(login)
                self.accounts_lock.notify_all()

    def _account_from_response(
        self, login: str, response: OperationResponse
    ) -> Optional[Account]:
        if response.code != OperationResponse.SUCCEED or not isinstance(
            response.body, int
        ):
            return None
        account = Account(login)
        account.active_session = response.body
        account.init_data_storage(self.server_accounts_data)
        return account

    def call_register(self, login: str, password: str) -> OperationResponse:
        return self._call_auth("register", login, password)

    def call_login(self, login: str, password: str) -> OperationResponse:
        return self._call_auth("login", login, password)

    def _call_auth(self, method: str, login: str, password: str) -> OperationResponse:
        response = getattr(self.server_auth_data, method)(login, password)
        account = self._account_from_response(login, response)
        return (
            response
            if account is None
            else OperationResponse(OperationResponse.SUCCEED, account)
        )

    def call_logout(self, account: Account) -> OperationResponse:
        session = account.get_active_session()
        if session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)
        return self.server_auth_data.logout(account.get_login(), session)

    def logout(self, account: Optional[Account]) -> bool:
        if account is None or not account.get_login():
            self.register_exception(
                OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
            )
            return False
        with self.accounts_lock:
            cached = self.active_accounts.get(account.get_login())
        if cached is None:
            self.register_exception(
                OperationException(OperationResponse(OperationResponse.NOT_LOGGED))
            )
            return False
        response = self.call_logout(cached)
        if response.code == OperationResponse.SUCCEED:
            with self.accounts_lock:
                if self.active_accounts.get(account.get_login()) is cached:
                    del self.active_accounts[account.get_login()]
            return True
        self.register_exception(OperationException(response))
        return False

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)
