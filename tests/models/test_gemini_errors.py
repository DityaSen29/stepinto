"""Use the real library against a fake server that fails in different ways."""

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from google import genai

from stepinto.models.base import LimitReachedError, ModelError, TemporaryError
from stepinto.models.gemini import HTTP_OPTIONS, GeminiModel


class FailingServer(ThreadingHTTPServer):
    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.failure = ""
        self.requests = 0


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *arguments):
        pass

    def do_POST(self):
        self.server.requests += 1
        self.rfile.read(int(self.headers.get("content-length", 0)))
        failure = self.server.failure
        if failure == "hangs":
            time.sleep(1)
        elif failure == "junk":
            self._send(200, b"<html>")
        elif failure.isdigit():
            self._send(int(failure), b"{}")
        self.close_connection = True

    def _send(self, status, body):
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.send_header("retry-after", "7")
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def server():
    server = FailingServer()
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="module")
def model(server):
    """Shared, because creating a client takes about a second."""
    address = f"http://127.0.0.1:{server.server_port}/"
    options = {**HTTP_OPTIONS, "timeout": 500, "base_url": address}
    model = GeminiModel("fake-key")
    model._client = genai.Client(api_key="fake-key", http_options=options)
    return model


@pytest.mark.parametrize(
    ("failure", "kind", "advice"),
    [
        ("hangs", TemporaryError, "took too long"),
        ("drops", TemporaryError, "internet connection"),
        ("junk", TemporaryError, "couldn't read"),
        ("500", TemporaryError, "busy"),
        ("503", TemporaryError, "busy"),
        ("408", TemporaryError, "took too long"),
        ("429", LimitReachedError, "free limit"),
        ("401", ModelError, "API key"),
        ("404", ModelError, "/model"),
        ("400", ModelError, "error 400"),
    ],
)
def test_real_failures_become_advice(server, model, failure, kind, advice):
    server.failure = failure
    server.requests = 0
    with pytest.raises(ModelError, match=advice) as caught:
        model.reply([], "", [])
    assert type(caught.value) is kind
    assert server.requests == 1  # The library must not retry in silence.
    if kind is LimitReachedError:
        assert caught.value.retry_after_seconds == 7
