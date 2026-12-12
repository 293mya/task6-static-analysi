import os
import socket
import time
import pytest
from secrets import token_hex
from subprocess import Popen, STDOUT, TimeoutExpired
from tempfile import TemporaryFile
from pathlib import Path

from ru.hse.client.Client import Client
from ru.hse.client.AccountManager import AccountManager
from ru.hse.client.ApiClient import ApiClient
from ru.hse.OperationResponse import OperationResponse


def _wait_port(
    host: str, port: int, process: Popen, log, timeout_s: float = 10.0
) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if process.poll() is not None:
            log.seek(0)
            raise RuntimeError(log.read())
        try:
            with socket.create_connection((host, port), timeout=0.3):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"Server did not start on {host}:{port} within {timeout_s}s")


def _reserve_zero_session(server_url: str) -> None:
    """Reserve session zero because the client represents no session as None."""
    api = ApiClient(server_url)
    deadline = time.time() + 5
    while time.time() < deadline:
        login = f"boot_{token_hex(5)}"
        password = AccountManager.get_encoded_password("bootstrapPassword")
        response = api.register(login, password)
        if response.code == OperationResponse.SUCCEED:
            assert response.body == 0
            assert api.logout(login, response.body).code == OperationResponse.SUCCEED
            return
        assert response.code == OperationResponse.UNDEFINED_ERROR
        time.sleep(0.1)
    pytest.fail("Server did not become ready for registration within 5 seconds")


@pytest.mark.system
class TestServerClientSystem:
    @pytest.fixture(scope="module", autouse=True)
    def server_for_tests(self):
        server_url = os.getenv("SERVER_URL")
        if server_url:
            yield "external-server"
            return

        project_root = Path(__file__).resolve().parents[4]
        server_dir = project_root / "server"
        jar_path = server_dir / "HomeTask04Java.jar"

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as port_socket:
            port_socket.bind(("127.0.0.1", 0))
            port = port_socket.getsockname()[1]

        with TemporaryFile(mode="w+") as log:
            process = Popen(
                ["java", "-jar", str(jar_path), str(port)],
                cwd=str(server_dir),
                stdout=log,
                stderr=STDOUT,
            )
            os.environ["SERVER_URL"] = f"http://127.0.0.1:{port}"
            try:
                _wait_port("127.0.0.1", port, process, log, timeout_s=12)
                _reserve_zero_session(os.environ["SERVER_URL"])
                yield "local-server"
            finally:
                os.environ.pop("SERVER_URL", None)
                process.terminate()
                try:
                    process.wait(timeout=5)
                except TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)

    def setup_method(self):
        self.client = Client(os.getenv("SERVER_URL", "http://localhost:7000"), None)

    def test_client_register_success(self):
        # arrange
        login = f"r_{token_hex(5)}"

        # act
        account = self.client.register(login, "somePassword")

        # assert
        assert account is not None
        assert account.active_session

        self.client.logout(account)

    def test_client_login_success(self):
        # arrange
        login = f"l_{token_hex(5)}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)

        # act
        account = self.client.login(login, "somePassword")

        # assert
        assert account is not None
        assert account.active_session

        self.client.logout(account)
