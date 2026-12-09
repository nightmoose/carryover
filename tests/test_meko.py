import json
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from carryover.meko import MekoClient, MekoError


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode() or "{}")
        self.server.seen.append(
            {
                "method": body.get("method"),
                "session": self.headers.get("Mcp-Session-Id"),
                "authorization": self.headers.get("Authorization"),
                "user_agent": self.headers.get("User-Agent"),
                "accept": self.headers.get("Accept"),
                "content_type": self.headers.get("Content-Type"),
                "body": body,
            }
        )
        method = body.get("method")
        if method == "initialize":
            self._send(
                200,
                {
                    "jsonrpc": "2.0",
                    "id": body["id"],
                    "result": {"protocolVersion": "2025-06-18", "capabilities": {}},
                },
                session="sess-test",
            )
            return
        if method == "notifications/initialized":
            self._send_empty(202)
            return
        if method == "tools/call":
            name = body["params"]["name"]
            arguments = body["params"]["arguments"]
            mode = self.server.mode
            if name == "boom":
                self._send(
                    200,
                    {
                        "jsonrpc": "2.0",
                        "id": body["id"],
                        "error": {"code": -32000, "message": f"bad {self.server.token} used"},
                    },
                )
                return
            if mode == "sse" or name == "echo_sse":
                result = _ok_result({"echo": arguments, "channel": "sse"})
                payload = json.dumps({"jsonrpc": "2.0", "id": body["id"], "result": result})
                raw = f"event: message\ndata: {payload}\n\n".encode()
                self._send_bytes(200, raw, "text/event-stream", session="sess-test")
                return
            if name == "wrapped":
                inner = json.dumps({"datapack_id": "dp-1", "name": arguments.get("name")})
                result = {
                    "content": [{"type": "text", "text": inner}],
                    "structuredContent": {"result": inner},
                }
            elif name == "text_json":
                result = {"content": [{"type": "text", "text": json.dumps({"a": 1})}]}
            elif name == "text_plain":
                result = {"content": [{"type": "text", "text": "hello"}]}
            elif name == "inner_error":
                inner = json.dumps(
                    {
                        "detail": "Pass conversation_id from the stored chat.",
                        "error": "conversation_id_required",
                    }
                )
                result = {"content": [{"type": "text", "text": inner}], "structuredContent": {"result": inner}}
            elif name == "flagged":
                result = {
                    "isError": True,
                    "content": [{"type": "text", "text": "tool failed hard"}],
                }
            elif name == "memory_add":
                result = _ok_result({"results": [{"id": "mem-1", "memory": arguments.get("text"), "event": "ADD"}]})
                # Surface the metadata argument by echoing it inside the payload the client returns.
                result = _ok_result(
                    {
                        "results": [{"id": "mem-1", "event": "ADD"}],
                        "saw_metadata": arguments.get("metadata"),
                    }
                )
            else:
                result = _ok_result({"ok": True, "tool": name})
            self._send(200, {"jsonrpc": "2.0", "id": body["id"], "result": result}, session="sess-test")
            return
        self._send(200, {"jsonrpc": "2.0", "id": body.get("id"), "error": {"message": "unexpected"}})

    def _send(self, code: int, payload: dict, session: str | None = None) -> None:
        self._send_bytes(code, json.dumps(payload).encode(), "application/json", session)

    def _send_bytes(self, code: int, raw: bytes, content_type: str, session: str | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        if session:
            self.send_header("Mcp-Session-Id", session)
        self.end_headers()
        self.wfile.write(raw)

    def _send_empty(self, code: int) -> None:
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, fmt: str, *args) -> None:
        return


def _ok_result(payload: dict) -> dict:
    text = json.dumps(payload)
    return {"content": [{"type": "text", "text": text}], "structuredContent": payload}


@pytest.fixture
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    httpd.seen = []
    httpd.mode = "json"
    httpd.token = "mko_tkn_testvalue"
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/mcp"
    try:
        yield httpd, url
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_json_session_and_headers(server):
    httpd, url = server
    client = MekoClient(url=url, token=httpd.token)
    result = client.call("echo", query="orders")
    assert result == {"ok": True, "tool": "echo"}
    calls = [item for item in httpd.seen if item["method"] == "tools/call"]
    assert calls[0]["session"] == "sess-test"
    assert calls[0]["authorization"] == f"Bearer {httpd.token}"
    assert calls[0]["user_agent"] == "carryover/0.1"
    assert "text/event-stream" in calls[0]["accept"]
    assert calls[0]["content_type"] == "application/json"
    assert any(item["method"] == "notifications/initialized" for item in httpd.seen)


def test_sse_and_wrapped_real_shape(server):
    httpd, url = server
    client = MekoClient(url=url, token="mko_tkn_testvalue")
    echoed = client.call("echo_sse", query="money")
    assert echoed == {"echo": {"query": "money"}, "channel": "sse"}
    wrapped = client.call("wrapped", name="carryover-probe")
    assert wrapped == {"datapack_id": "dp-1", "name": "carryover-probe"}
    assert client.call("text_json") == {"a": 1}
    assert client.call("text_plain") == {"text": "hello"}


def test_error_mapping_redacts_token(server):
    httpd, url = server
    client = MekoClient(url=url, token=httpd.token)
    with pytest.raises(MekoError) as exc:
        client.call("boom")
    assert httpd.token not in str(exc.value)
    assert "bad" in str(exc.value)
    with pytest.raises(MekoError) as inner:
        client.call("inner_error")
    assert "conversation_id" in str(inner.value)
    with pytest.raises(MekoError) as flagged:
        client.call("flagged")
    assert "tool failed hard" in str(flagged.value)


def test_memory_add_serializes_metadata(server):
    httpd, url = server
    client = MekoClient(url=url, token="mko_tkn_testvalue")
    result = client.memory_add(
        "ORG-SEC-01: hash it",
        conversation_id="conv-1",
        metadata={"kind": "standard", "rule_id": "ORG-SEC-01"},
        datapack_id="dp-1",
    )
    assert result["saw_metadata"] == '{"kind": "standard", "rule_id": "ORG-SEC-01"}'


def test_debug_redacts_raw_response(server, capsys, monkeypatch):
    httpd, url = server
    monkeypatch.setenv("CARRYOVER_DEBUG", "1")
    client = MekoClient(url=url, token=httpd.token)
    with pytest.raises(MekoError):
        client.call("boom")
    err = capsys.readouterr().err
    assert httpd.token not in err
    assert "[REDACTED]" in err


def test_env_token_skips_cli(monkeypatch):
    monkeypatch.setenv("MEKO_TOKEN", "env-token")

    def boom(*_args, **_kwargs):
        raise AssertionError("meko token should not run")

    monkeypatch.setattr(subprocess, "run", boom)
    client = MekoClient(url="http://127.0.0.1:9/mcp")
    assert client.token == "env-token"


def test_local_token_from_cli(monkeypatch):
    monkeypatch.delenv("MEKO_TOKEN", raising=False)
    monkeypatch.delenv("MEKO_URL", raising=False)

    def fake_run(cmd, **_kwargs):
        assert cmd == ["meko", "token"]

        class Proc:
            returncode = 0
            stdout = "from-cli\n"
            stderr = ""

        return Proc()

    monkeypatch.setattr(subprocess, "run", fake_run)
    client = MekoClient(url="http://localhost:7777/mcp")
    assert client.token == "from-cli"


def test_cloud_requires_token(monkeypatch):
    monkeypatch.delenv("MEKO_TOKEN", raising=False)

    def boom(*_args, **_kwargs):
        raise AssertionError("meko token should not run for cloud")

    monkeypatch.setattr(subprocess, "run", boom)
    with pytest.raises(MekoError) as exc:
        MekoClient(url="https://mcp.mekodata.ai/mcp")
    assert "MEKO_TOKEN" in str(exc.value)
    assert os.environ.get("MEKO_TOKEN") in (None, "")
