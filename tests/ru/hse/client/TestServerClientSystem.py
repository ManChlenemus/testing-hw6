import os
import socket
import time
from pathlib import Path
from subprocess import PIPE, STDOUT, Popen, TimeoutExpired
from uuid import uuid4

import pytest

from ru.hse.client.Client import Client

LOCAL_HOST = "127.0.0.1"
LOCAL_PORT = 7000


def _wait_server(process: Popen, log_path: Path, timeout_s: float = 20.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        status = process.poll()
        if status is not None:
            raise RuntimeError(f"Server exited during startup with code {status}")
        # Jetty can listen before the application has registered its routes.
        if "Server is running on http://localhost:7000" not in log_path.read_text(
            encoding="utf-8", errors="replace"
        ):
            time.sleep(0.1)
            continue
        try:
            with socket.create_connection((LOCAL_HOST, LOCAL_PORT), timeout=0.3):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"Server did not start on {LOCAL_HOST}:{LOCAL_PORT} in time")


def _stop_local_server(process: Popen) -> None:
    if process.poll() is not None:
        return
    try:
        process.communicate("stop\n", timeout=5)
    except TimeoutExpired:
        process.terminate()
        try:
            process.wait(timeout=3)
        except TimeoutExpired:
            process.kill()
            process.wait()


class TestServerClientSystem:
    @pytest.fixture(scope="module", autouse=True)
    def server_for_tests(self, tmp_path_factory):
        if os.getenv("SERVER_URL"):
            yield
            return

        with socket.socket() as probe:
            probe.settimeout(0.3)
            if probe.connect_ex((LOCAL_HOST, LOCAL_PORT)) == 0:
                raise RuntimeError(
                    f"Local test port {LOCAL_HOST}:{LOCAL_PORT} is in use"
                )

        project_root = Path(__file__).resolve().parents[4]
        jar_path = project_root / "server" / "HomeTask04Java.jar"
        run_dir = tmp_path_factory.mktemp("client-system-server")
        log_path = run_dir / "server.log"
        with log_path.open("w", encoding="utf-8") as log, Popen(
            ["java", "-jar", str(jar_path)],
            cwd=run_dir,
            stdin=PIPE,
            stdout=log,
            stderr=STDOUT,
            text=True,
        ) as process:
            try:
                try:
                    _wait_server(process, log_path)
                except RuntimeError as exc:
                    exc.add_note(log_path.read_text(encoding="utf-8", errors="replace"))
                    raise
                yield
            finally:
                _stop_local_server(process)

    def setup_method(self):
        url = os.getenv("SERVER_URL") or f"http://{LOCAL_HOST}:{LOCAL_PORT}"
        self.client = Client(url, None)

    def test_client_register_success(self):
        login = f"register_{uuid4().hex[:12]}"
        account = self.client.register(login, "somePassword")

        assert account is not None
        assert isinstance(account.active_session, int)
        assert account.active_session >= 0

        self.client.logout(account)

    def test_client_login_success(self):
        login = f"relogin_{uuid4().hex[:12]}"
        account = self.client.register(login, "somePassword")
        assert account is not None
        self.client.logout(account)

        account = self.client.login(login, "somePassword")

        assert account is not None
        assert isinstance(account.active_session, int)
        assert account.active_session >= 0

        self.client.logout(account)
