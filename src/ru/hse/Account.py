from typing import Optional

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse


class Account:
    def __init__(self, login: str) -> None:
        self.storage: Optional[IAccountDataSource] = None
        self.login = login
        self.active_session: Optional[int] = None

    def get_login(self) -> str:
        return self.login

    def get_active_session(self) -> Optional[int]:
        return self.active_session

    def withdraw(self, amount: float) -> OperationResponse:
        return self._perform_data_operation("withdraw", amount)

    def deposit(self, amount: float) -> OperationResponse:
        return self._perform_data_operation("deposit", amount)

    def get_balance(self) -> OperationResponse:
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        return self._normalize_response(
            self.storage.get_balance(self.login, self.active_session)
        )

    def init_data_storage(self, accounts_data: IAccountDataSource) -> None:
        self.storage = accounts_data

    def _perform_data_operation(self, name: str, amount: float) -> OperationResponse:
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        operation = getattr(self.storage, name)
        return self._normalize_response(
            operation(self.login, self.active_session, amount)
        )

    @staticmethod
    def _normalize_response(response: OperationResponse) -> OperationResponse:
        if response.code in {
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.NOT_LOGGED,
            OperationResponse.INCORRECT_SESSION,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.NO_MONEY,
            OperationResponse.SUCCEED,
        }:
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
