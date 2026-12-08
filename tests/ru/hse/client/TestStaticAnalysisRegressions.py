from unittest.mock import Mock, patch

import requests

from ru.hse.OperationResponse import OperationResponse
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
