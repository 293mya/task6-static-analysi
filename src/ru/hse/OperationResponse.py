import base64
import binascii
import json
import struct
from typing import Any, ClassVar


class OperationResponse:
    _JAVA_STREAM_HEADER = b"\xac\xed\x00\x05"
    _TC_OBJECT = 0x73
    _TC_CLASSDESC = 0x72
    _TC_ENDBLOCKDATA = 0x78
    _TC_NULL = 0x70
    _JAVA_NUMBER_CLASS = b"java.lang.Number"
    _JAVA_NUMBER_UID = b"\x86\xac\x95\x1d\x0b\x94\xe0\x8b"
    _JAVA_NUMBER_FLAGS = 0x02
    _JAVA_NUMBER_SPECS = {
        b"java.lang.Long": (b";\x8b\xe4\x90\xcc\x8f#\xdf", b"J", 8),
        b"java.lang.Integer": (b"\x12\xe2\xa0\xa4\xf7\x81\x878", b"I", 4),
        b"java.lang.Double": (b"\x80\xb3\xc2J)k\xfb\x04", b"D", 8),
    }
    _MAX_LEGACY_STREAM_BYTES = 256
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
        except ValueError:
            try:
                return cls(int(value))
            except ValueError:
                return cls(cls.UNDEFINED_ERROR, value)
        try:
            if mode == 1:
                return cls(code, body)
            if mode == 2:
                return cls(code, cls._response_from_string(body))
            if mode == 3:
                return cls(code, cls.from_string(body))
            return cls(cls.UNDEFINED_ERROR, value)
        except ValueError:
            return cls(cls.INCORRECT_RESPONSE, value)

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
        try:
            data = base64.b64decode(value, validate=True)
        except binascii.Error as error:
            raise ValueError("response body must be Base64") from error
        try:
            return json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return OperationResponse._decode_legacy_number(data)

    @staticmethod
    def _decode_legacy_number(data: bytes) -> Any:
        """Decode only numeric values emitted by the bundled Java 17 server.

        The former implementation handed arbitrary bytes to ``javaobj.load``.
        This parser neither loads classes nor constructs objects: it accepts only
        a bounded Java-serialization stream containing a Long, Integer, or
        Double and reads its terminal primitive field.
        """
        if len(data) > OperationResponse._MAX_LEGACY_STREAM_BYTES:
            raise ValueError("unsupported legacy response")
        offset = 0
        try:
            offset = OperationResponse._expect(
                data, offset, OperationResponse._JAVA_STREAM_HEADER
            )
            offset = OperationResponse._expect_byte(
                data, offset, OperationResponse._TC_OBJECT
            )
            offset = OperationResponse._expect_byte(
                data, offset, OperationResponse._TC_CLASSDESC
            )
            class_name, offset = OperationResponse._read_utf(data, offset)
            spec = OperationResponse._JAVA_NUMBER_SPECS.get(class_name)
            if spec is None:
                raise ValueError("unsupported legacy response")
            serial_uid, field_type, value_size = spec
            offset = OperationResponse._expect(data, offset, serial_uid)
            offset = OperationResponse._expect_byte(
                data, offset, OperationResponse._JAVA_NUMBER_FLAGS
            )
            offset = OperationResponse._expect(data, offset, b"\x00\x01")
            offset = OperationResponse._expect(data, offset, field_type)
            field_name, offset = OperationResponse._read_utf(data, offset)
            if field_name != b"value":
                raise ValueError("unsupported legacy response")
            offset = OperationResponse._expect_byte(
                data, offset, OperationResponse._TC_ENDBLOCKDATA
            )
            offset = OperationResponse._expect_byte(
                data, offset, OperationResponse._TC_CLASSDESC
            )
            superclass, offset = OperationResponse._read_utf(data, offset)
            if superclass != OperationResponse._JAVA_NUMBER_CLASS:
                raise ValueError("unsupported legacy response")
            offset = OperationResponse._expect(
                data, offset, OperationResponse._JAVA_NUMBER_UID
            )
            offset = OperationResponse._expect_byte(
                data, offset, OperationResponse._JAVA_NUMBER_FLAGS
            )
            offset = OperationResponse._expect(data, offset, b"\x00\x00")
            offset = OperationResponse._expect_byte(
                data, offset, OperationResponse._TC_ENDBLOCKDATA
            )
            offset = OperationResponse._expect_byte(
                data, offset, OperationResponse._TC_NULL
            )
            value = data[offset : offset + value_size]
            if len(value) != value_size or offset + value_size != len(data):
                raise ValueError("unsupported legacy response")
        except (IndexError, ValueError):
            raise ValueError("unsupported legacy response") from None
        return OperationResponse._decode_legacy_value(class_name, value)

    @staticmethod
    def _expect(data: bytes, offset: int, expected: bytes) -> int:
        if data[offset : offset + len(expected)] != expected:
            raise ValueError("unsupported legacy response")
        return offset + len(expected)

    @staticmethod
    def _expect_byte(data: bytes, offset: int, expected: int) -> int:
        if offset >= len(data) or data[offset] != expected:
            raise ValueError("unsupported legacy response")
        return offset + 1

    @staticmethod
    def _read_utf(data: bytes, offset: int) -> tuple[bytes, int]:
        if offset + 2 > len(data):
            raise ValueError("unsupported legacy response")
        length = int.from_bytes(data[offset : offset + 2], byteorder="big")
        start = offset + 2
        end = start + length
        if end > len(data):
            raise ValueError("unsupported legacy response")
        return data[start:end], end

    @staticmethod
    def _decode_legacy_value(class_name: bytes, data: bytes) -> Any:
        if class_name == b"java.lang.Double":
            return struct.unpack(">d", data)[0]
        return int.from_bytes(data, byteorder="big", signed=True)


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
