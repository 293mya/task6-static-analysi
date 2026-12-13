import base64
import struct
from threading import Event, Thread
from unittest.mock import Mock, patch

import requests
import pytest

from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.AccountManager import AccountManager
from ru.hse.client.ApiClient import ApiClient


def _java_boxed_number(class_name: bytes, field_type: bytes, value: bytes) -> bytes:
    serial_uids = {
        b"java.lang.Long": b";\x8b\xe4\x90\xcc\x8f#\xdf",
        b"java.lang.Integer": b"\x12\xe2\xa0\xa4\xf7\x81\x878",
        b"java.lang.Double": b"\x80\xb3\xc2J)k\xfb\x04",
    }
    return (
        b"\xac\xed\x00\x05sr"
        + len(class_name).to_bytes(2, "big")
        + class_name
        + serial_uids[class_name]
        + b"\x02\x00\x01"
        + field_type
        + b"\x00\x05valuexr\x00\x10java.lang.Number"
        + b"\x86\xac\x95\x1d\x0b\x94\xe0\x8b\x02\x00\x00xp"
        + value
    )


class TestStaticAnalysisRegressions:
    def test_response_json_round_trip(self):
        response = OperationResponse(OperationResponse.SUCCEED, {"balance": 125.5})

        restored = OperationResponse.from_string(response.to_result_string())

        assert restored.code == OperationResponse.SUCCEED
        assert restored.body == {"balance": 125.5}

    @patch("ru.hse.client.ApiClient.requests.post")
    def test_post_uses_json_and_timeout(self, post: Mock):
        http_response = Mock()
        http_response.text = "0"
        post.return_value = http_response
        client = ApiClient("https://example.test/")

        response = client.deposit("student", 42, 10.0)

        assert response.code == OperationResponse.SUCCEED
        post.assert_called_once_with(
            "https://example.test/account/deposit",
            json={"login": "student", "session": 42, "amount": 10.0},
            timeout=ApiClient.REQUEST_TIMEOUT_SECONDS,
        )

    @patch("ru.hse.client.ApiClient.requests.post")
    def test_http_error_becomes_operation_error(self, post: Mock):
        http_response = Mock()
        http_response.raise_for_status.side_effect = requests.HTTPError("unexpected")
        post.return_value = http_response
        client = ApiClient("https://example.test")

        response = client.login("student", "password")

        assert response.code == OperationResponse.UNDEFINED_ERROR

    @patch("ru.hse.client.ApiClient.requests.post")
    def test_connection_error_becomes_connection_error(self, post: Mock):
        post.side_effect = requests.ConnectionError("offline")
        client = ApiClient("https://example.test")

        response = client.login("student", "password")

        assert response.code == OperationResponse.CONNECTION_ERROR
        post.assert_called_once_with(
            "https://example.test/login",
            json={"login": "student", "password": "password"},
            timeout=ApiClient.REQUEST_TIMEOUT_SECONDS,
        )

    @patch("ru.hse.client.ApiClient.requests.get")
    def test_ping_retries_and_defaults_to_https(self, get: Mock):
        get.side_effect = [requests.Timeout("slow"), Mock(ok=False), Mock(ok=True)]

        assert ApiClient("https://example.test").ping("status.example.test", 2)

        assert get.call_count == 3
        get.assert_called_with(
            "https://status.example.test", timeout=ApiClient.REQUEST_TIMEOUT_SECONDS
        )

    def test_external_http_api_url_is_rejected(self):
        with pytest.raises(ValueError, match="HTTPS"):
            ApiClient("http://example.test")

    def test_loopback_http_api_url_is_allowed_for_java_system_server(self):
        client = ApiClient("http://127.0.0.1:7000/")

        assert client.connection_uri == "http://127.0.0.1:7000"

    def test_external_http_ping_url_is_rejected(self):
        with pytest.raises(ValueError, match="HTTPS"):
            ApiClient("https://example.test").ping("http://status.example.test", 0)

    def test_invalid_encoded_body_is_reported_as_incorrect_response(self):
        response = OperationResponse.from_string("0|2|not-base64!")

        assert response.code == OperationResponse.INCORRECT_RESPONSE

    @pytest.mark.parametrize(
        ("payload", "expected"),
        [
            (
                _java_boxed_number(
                    b"java.lang.Long", b"J", (42).to_bytes(8, "big", signed=True)
                ),
                42,
            ),
            (
                _java_boxed_number(
                    b"java.lang.Integer", b"I", (-42).to_bytes(4, "big", signed=True)
                ),
                -42,
            ),
            (
                _java_boxed_number(b"java.lang.Double", b"D", struct.pack(">d", 12.5)),
                12.5,
            ),
        ],
    )
    def test_legacy_java_numbers_are_decoded_without_object_deserialization(
        self, payload: bytes, expected: float
    ):
        encoded = base64.b64encode(payload).decode("ascii")

        response = OperationResponse.from_string(f"0|2|{encoded}")

        assert response.code == OperationResponse.SUCCEED
        assert response.body == expected

    @pytest.mark.parametrize(
        "payload",
        [
            b"\x00\x00\x00\x00",
            _java_boxed_number(b"java.lang.Long", b"J", b"\x00" * 8).replace(
                b"java.lang.Long", b"java.lang.Date", 1
            ),
            _java_boxed_number(b"java.lang.Long", b"J", b"\x00" * 8)[:-1],
            b"\xac\xed\x00\x05" + b"x" * 253,
        ],
    )
    def test_invalid_legacy_streams_are_rejected(self, payload: bytes):
        with pytest.raises(ValueError, match="unsupported legacy response"):
            OperationResponse._decode_legacy_number(payload)

    def test_authentication_network_call_does_not_hold_accounts_lock(self):
        auth_source = Mock()
        data_source = Mock()
        manager = AccountManager(auth_source, data_source)

        def check_lock(login: str, password: str) -> OperationResponse:
            assert manager.accounts_lock.acquire(blocking=False)
            manager.accounts_lock.release()
            return OperationResponse(OperationResponse.SUCCEED, 42)

        auth_source.login.side_effect = check_lock

        account = manager.login("student", "password")

        assert account is not None
        assert account.get_active_session() == 42

    def test_second_login_waits_for_first_login_of_same_account(self):
        auth_source = Mock()
        manager = AccountManager(auth_source, Mock())
        first_request_started = Event()
        finish_first_request = Event()
        accounts = []

        def delayed_login(login: str, password: str) -> OperationResponse:
            first_request_started.set()
            assert finish_first_request.wait(timeout=1)
            return OperationResponse(OperationResponse.SUCCEED, 42)

        auth_source.login.side_effect = delayed_login
        first = Thread(target=lambda: accounts.append(manager.login("student", "pw")))
        second = Thread(target=lambda: accounts.append(manager.login("student", "pw")))

        first.start()
        assert first_request_started.wait(timeout=1)
        second.start()
        assert auth_source.login.call_count == 1
        finish_first_request.set()
        first.join(timeout=1)
        second.join(timeout=1)

        assert auth_source.login.call_count == 1
        assert sum(account is not None for account in accounts) == 1
