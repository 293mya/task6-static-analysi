import base64
import json
from io import BytesIO
from typing import Any, ClassVar

from javaobj import load


class OperationResponse:
    SUCCEED = 0
    ALREADY_LOGGED = 1
    NOT_LOGGED = 2
    NO_USER_INCORRECT_PASSWORD = 3
    INCORRECT_RESPONSE = 4
    UNDEFINED_ERROR = 5
    INCORRECT_SESSION = 6
    NO_MONEY = 7
    ENCODING_ERROR = 8
    ALREADY_INITIATED = 9
    NULL_ARGUMENT = 10
    CONNECTION_ERROR = 11
    NO_USER_INCORRECT_PASSWORD_RESPONSE: ClassVar["OperationResponse"]
    UNDEFINED_ERROR_RESPONSE: ClassVar["OperationResponse"]
    NOT_LOGGED_RESPONSE: ClassVar["OperationResponse"]
    INCORRECT_SESSION_RESPONSE: ClassVar["OperationResponse"]
    CONNECTION_ERROR_RESPONSE: ClassVar["OperationResponse"]

    def __init__(self, code: int, body: Any = None) -> None:
        self.code = code
        self.body = body

    def to_result_string(self) -> str:
        result = str(self.code)
        if self.body is None:
            return result
        if isinstance(self.body, OperationResponse):
            return f"{result}|3|{self.body.to_result_string()}"
        if isinstance(self.body, str):
            return f"{result}|1|{self.body}"
        return f"{result}|2|{self._response_to_string(self.body)}"

    @classmethod
    def from_string(cls, value: str) -> "OperationResponse":
        try:
            code_text, mode_text, body = value.split("|", 2)
            code, mode = int(code_text), int(mode_text)
            if mode == 1:
                return cls(code, body)
            if mode == 2:
                return cls(code, cls._response_from_string(body))
            if mode == 3:
                return cls(code, cls.from_string(body))
            return cls(cls.UNDEFINED_ERROR, value)
        except ValueError:
            try:
                return cls(int(value))
            except ValueError:
                return cls(cls.UNDEFINED_ERROR, value)

    @classmethod
    def code_to_error_message(cls, code: int) -> str:
        messages = {
            cls.SUCCEED: "SUCCEED",
            cls.ALREADY_LOGGED: "ALREADY LOGGED OR REGISTERED",
            cls.NOT_LOGGED: "NOT LOGGED",
            cls.NO_USER_INCORRECT_PASSWORD: "INCORRECT PASSWORD OR NO SUCH USER",
            cls.INCORRECT_RESPONSE: "INCORRECT RESPONSE",
            cls.UNDEFINED_ERROR: "UNDEFINED ERROR",
            cls.INCORRECT_SESSION: "INCORRECT SESSION NUMBER",
            cls.NO_MONEY: "NOT ENOUGH MONEY ON BALANCE",
            cls.ENCODING_ERROR: "ENCODING CANNOT BE MADE",
            cls.ALREADY_INITIATED: "ACCOUNT WAS ALREADY INITIATED",
            cls.NULL_ARGUMENT: "Null argument is prohibited",
            cls.CONNECTION_ERROR: "No connection to server",
        }
        return messages.get(code, f"CODE_{code}")

    def __str__(self) -> str:
        result = self.code_to_error_message(self.code)
        return f"{result}[{self.body}]" if self.body is not None else result

    @staticmethod
    def _response_to_string(obj: Any) -> str:
        serialized = json.dumps(obj).encode("utf-8")
        return base64.b64encode(serialized).decode("ascii")

    @staticmethod
    def _response_from_string(value: str) -> Any:
        data = base64.b64decode(value)
        try:
            return json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return load(BytesIO(data)).value


OperationResponse.NO_USER_INCORRECT_PASSWORD_RESPONSE = OperationResponse(
    OperationResponse.NO_USER_INCORRECT_PASSWORD
)
OperationResponse.UNDEFINED_ERROR_RESPONSE = OperationResponse(
    OperationResponse.UNDEFINED_ERROR
)
OperationResponse.NOT_LOGGED_RESPONSE = OperationResponse(OperationResponse.NOT_LOGGED)
OperationResponse.INCORRECT_SESSION_RESPONSE = OperationResponse(
    OperationResponse.INCORRECT_SESSION
)
OperationResponse.CONNECTION_ERROR_RESPONSE = OperationResponse(
    OperationResponse.CONNECTION_ERROR
)
