"""Which failed calls are sent again, and what the customer reads when they still fail: the real SDK
against a small server on this computer that answers with errors. Run with:  uv run pytest"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from google import genai

import config
from garagedesk import errors, llm

REAL_CLIENT = llm.client          # before conftest.py replaces it for each test


@pytest.fixture
def gemini(monkeypatch):
    """A stand-in for the API: answers each request with the next status in `statuses`, and counts them."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            status = self.server.statuses[min(self.server.requests, len(self.server.statuses) - 1)]
            self.server.requests += 1
            body = json.dumps({"id": "r1", "status": "completed", "steps": []} if status == 200
                              else {"error": {"code": status, "message": "secret details"}}).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.statuses, server.requests = [200], 0
    threading.Thread(target=server.serve_forever, daemon=True).start()
    real = genai.Client

    def local_client(api_key, http_options):
        http_options.base_url = f"http://127.0.0.1:{server.server_port}"
        return real(api_key=api_key, http_options=http_options)

    monkeypatch.setattr(genai, "Client", local_client)
    monkeypatch.setattr(config, "API_KEY", "not-used")
    monkeypatch.setattr(config, "API_ATTEMPTS", 2)      # one retry keeps the test fast
    monkeypatch.setattr(llm, "_client", None)
    monkeypatch.setattr(llm, "client", REAL_CLIENT)
    yield server
    server.shutdown()


def ask():
    return llm.ask("hello", None, "instruction", [])


@pytest.mark.parametrize("status", [500, 503])
def test_a_server_error_is_sent_again(gemini, status):
    gemini.statuses = [status, 200]
    assert ask().status == "completed"
    assert gemini.requests == 2


@pytest.mark.parametrize("status, requests, text, start_over", [
    (503, 2, errors.DOWN, False),       # still failing after the retry
    (429, 1, errors.BUSY, False),       # not sent again: the customer is asked to wait
    (404, 1, errors.LOST, True),
    (403, 1, errors.BROKEN, False),
])
def test_the_customer_reads_what_to_do(gemini, status, requests, text, start_over):
    gemini.statuses = [status]
    with pytest.raises(Exception) as caught:
        ask()
    assert gemini.requests == requests
    assert errors.user_message(caught.value) == (text, start_over)
