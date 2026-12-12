from unittest.mock import Mock, patch

import requests

from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.AccountManager import AccountManager
from ru.hse.client.ApiClient import ApiClient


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

    @patch("ru.hse.client.ApiClient.requests.get")
    def test_ping_retries_and_defaults_to_https(self, get: Mock):
        get.side_effect = [requests.Timeout("slow"), Mock(ok=False), Mock(ok=True)]

        assert ApiClient("https://example.test").ping("status.example.test", 2)

        assert get.call_count == 3
        get.assert_called_with(
            "https://status.example.test", timeout=ApiClient.REQUEST_TIMEOUT_SECONDS
        )

    def test_invalid_encoded_body_is_reported_as_incorrect_response(self):
        response = OperationResponse.from_string("0|2|not-base64!")

        assert response.code == OperationResponse.INCORRECT_RESPONSE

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
