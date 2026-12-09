"""Minimal MCP streamable-HTTP client for Meko (local or Cloud)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_URL = "http://127.0.0.1:7777/mcp"
PROTOCOL_VERSION = "2025-06-18"
USER_AGENT = "carryover/0.1"
_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class MekoError(Exception):
    """Raised when Meko or the MCP transport returns an error."""


def _is_local(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host in _LOCAL_HOSTS


def _rest_base(url: str) -> str | None:
    """Local Meko REST origin. Cloud has no call log. `MEKO_URL` without `/mcp`."""
    if not _is_local(url):
        return None
    parsed = urllib.parse.urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"


def _parse_calls_payload(payload: Any) -> tuple[list[dict[str, Any]], bool]:
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        payload = payload["data"]
    if isinstance(payload, dict):
        rows = payload.get("calls")
        more = bool(payload.get("more"))
    elif isinstance(payload, list):
        rows = payload
        more = False
    else:
        return [], False
    if not isinstance(rows, list):
        return [], False
    return [row for row in rows if isinstance(row, dict)], more


def _public_call(call: dict[str, Any]) -> dict[str, Any]:
    hidden = ("token", "authorization", "secret", "password")
    return {key: value for key, value in call.items() if not any(word in key.lower() for word in hidden)}


def fetch_call_log(url: str, token: str, *, page_limit: int = 100, max_pages: int = 50) -> list[dict[str, Any]] | None:
    """GET /api/v1/calls on local Meko. None on Cloud or any error. Never raises.

    Pages are newest-first. The next page is `before=<oldest id in this page>`
    while the payload's `more` flag is true (local Meko 1.20261207.0).
    """
    base = _rest_base(url)
    if base is None or not token:
        return None
    found: list[dict[str, Any]] = []
    seen: set[Any] = set()
    before: Any = None
    try:
        for _page in range(max_pages):
            query: dict[str, Any] = {"limit": page_limit}
            if before is not None:
                query["before"] = before
            target = base + "/api/v1/calls?" + urllib.parse.urlencode(query)
            request = urllib.request.Request(
                target,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                    "User-Agent": USER_AGENT,
                },
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read().decode("utf-8", "replace")
            batch, more = _parse_calls_payload(json.loads(raw))
            if not batch:
                break
            fresh: list[dict[str, Any]] = []
            for call in batch:
                marker = call.get("id")
                if marker in seen:
                    continue
                seen.add(marker)
                fresh.append(_public_call(call))
            if not fresh:
                break
            found.extend(fresh)
            if not more:
                break
            before = batch[-1].get("id")
            if before is None:
                break
    except (OSError, urllib.error.URLError, json.JSONDecodeError, ValueError, TimeoutError):
        return None
    return found


def _redact(text: str, token: str | None = None) -> str:
    secret = token if token is not None else (os.environ.get("MEKO_TOKEN") or "")
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


def _read_meko_token() -> str:
    try:
        proc = subprocess.run(
            ["meko", "token"],
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise MekoError(f"could not run `meko token`: {exc}") from exc
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise MekoError(f"`meko token` failed: {_redact(err)[:300]}")
    token = (proc.stdout or "").strip()
    if not token:
        raise MekoError("`meko token` returned an empty token")
    return token


def _first_text(result: dict[str, Any]) -> str | None:
    content = result.get("content")
    if not isinstance(content, list):
        return None
    for item in content:
        if isinstance(item, dict) and item.get("type") == "text" and "text" in item:
            return str(item["text"])
    return None


def _error_text(result: dict[str, Any]) -> str:
    text = _first_text(result) or "Meko tool returned an error"
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return text
    if isinstance(parsed, dict) and parsed.get("detail"):
        return str(parsed["detail"])
    return text


def _parse_rpc(raw: str, content_type: str, rpc_id: int | None, token: str) -> Any:
    if not raw or not raw.strip():
        return None
    messages: list[Any] = []
    stripped = raw.lstrip()
    is_sse = "text/event-stream" in content_type or stripped.startswith(("data:", "event:"))
    if is_sse:
        for line in raw.splitlines():
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if not payload or payload == "[DONE]":
                continue
            try:
                messages.append(json.loads(payload))
            except json.JSONDecodeError as exc:
                raise MekoError(f"invalid SSE JSON: {exc}") from exc
        if not messages:
            raise MekoError("SSE response contained no data")
    else:
        try:
            messages.append(json.loads(raw))
        except json.JSONDecodeError as exc:
            raise MekoError(f"invalid JSON response: {exc}") from exc
    chosen = None
    if rpc_id is not None:
        for message in messages:
            if isinstance(message, dict) and message.get("id") == rpc_id:
                chosen = message
                break
    if chosen is None:
        chosen = messages[-1]
    if not isinstance(chosen, dict):
        return chosen
    if "error" in chosen and "result" not in chosen:
        err = chosen["error"]
        if isinstance(err, dict):
            detail = err.get("message") or err.get("detail") or err
        else:
            detail = err
        raise MekoError(_redact(str(detail), token))
    return chosen.get("result", chosen)


def _extract_tool_result(result: Any, token: str) -> Any:
    """Return the tool payload.

    Local Meko (1.20261207.0) puts a JSON string in structuredContent.result.
    """
    if not isinstance(result, dict):
        return result
    if result.get("isError"):
        raise MekoError(_redact(_error_text(result), token))
    if "structuredContent" in result and result["structuredContent"] is not None:
        payload = result["structuredContent"]
    else:
        text = _first_text(result)
        if text is None:
            return {"text": ""}
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            return {"text": text}
    if isinstance(payload, dict) and isinstance(payload.get("result"), str):
        try:
            payload = json.loads(payload["result"])
        except json.JSONDecodeError:
            payload = {"text": payload["result"]}
    if isinstance(payload, dict) and "error" in payload and "detail" in payload:
        raise MekoError(_redact(str(payload.get("detail") or payload["error"]), token))
    return payload


def _json_object(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    return value


class MekoClient:
    """Streamable-HTTP MCP client. `call(tool, **args)` matches the offline stub."""

    def __init__(self, url: str | None = None, token: str | None = None) -> None:
        self.url = url or os.environ.get("MEKO_URL") or DEFAULT_URL
        if token is None:
            token = os.environ.get("MEKO_TOKEN")
        if not token and _is_local(self.url):
            token = _read_meko_token()
        if not token or not str(token).strip():
            raise MekoError("MEKO_TOKEN is not set")
        self.token = str(token).strip()
        self._session_id: str | None = None
        self._rpc_id = 0
        self._initialized = False

    def call(self, tool: str, **args: Any) -> Any:
        self._ensure_initialized()
        payload = {key: value for key, value in args.items() if value is not None}
        result = self._rpc("tools/call", {"name": tool, "arguments": payload})
        return _extract_tool_result(result, self.token)

    def datapack_list(self, **kwargs: Any) -> Any:
        return self.call("datapack_list", **kwargs)

    def datapack_create(self, name: str, **kwargs: Any) -> Any:
        return self.call("datapack_create", name=name, **kwargs)

    def datapack_describe(self, **kwargs: Any) -> Any:
        return self.call("datapack_describe", **kwargs)

    def datapack_update(self, datapack_id: str, **kwargs: Any) -> Any:
        return self.call("datapack_update", datapack_id=datapack_id, **kwargs)

    def datapack_delete(self, datapack_id: str, **kwargs: Any) -> Any:
        return self.call("datapack_delete", datapack_id=datapack_id, **kwargs)

    def datapack_metrics(self, **kwargs: Any) -> Any:
        return self.call("datapack_metrics", **kwargs)

    def memory_add(self, text: str, conversation_id: str, metadata: Any = None, **kwargs: Any) -> Any:
        return self.call(
            "memory_add",
            text=text,
            conversation_id=conversation_id,
            metadata=_json_object(metadata),
            **kwargs,
        )

    def memory_search(self, query: str, conversation_id: str, **kwargs: Any) -> Any:
        return self.call("memory_search", query=query, conversation_id=conversation_id, **kwargs)

    def memory_get_all(self, conversation_id: str, **kwargs: Any) -> Any:
        return self.call("memory_get_all", conversation_id=conversation_id, **kwargs)

    def memory_promote(self, conversation_id: str, memory_ids: list[str], **kwargs: Any) -> Any:
        return self.call(
            "memory_promote",
            conversation_id=conversation_id,
            memory_ids=memory_ids,
            **kwargs,
        )

    def context_search(self, query: str, conversation_id: str, **kwargs: Any) -> Any:
        return self.call("context_search", query=query, conversation_id=conversation_id, **kwargs)

    def conversation_create(self, **kwargs: Any) -> Any:
        if "metadata" in kwargs:
            kwargs["metadata"] = _json_object(kwargs["metadata"])
        return self.call("conversation_create", **kwargs)

    def conversation_add_message(
        self,
        conversation_id: str,
        input: str,
        output: str,
        metadata: Any = None,
        **kwargs: Any,
    ) -> Any:
        return self.call(
            "conversation_add_message",
            conversation_id=conversation_id,
            input=input,
            output=output,
            metadata=_json_object(metadata),
            **kwargs,
        )

    def conversation_list(self, **kwargs: Any) -> Any:
        return self.call("conversation_list", **kwargs)

    def conversation_get(self, conversation_id: str, **kwargs: Any) -> Any:
        return self.call("conversation_get", conversation_id=conversation_id, **kwargs)

    def knowledgebase_upload_file(self, path: str, conversation_id: str, **kwargs: Any) -> Any:
        return self.call(
            "knowledgebase_upload_file",
            path=path,
            conversation_id=conversation_id,
            **kwargs,
        )

    def knowledgebase_document_status(self, document_key: str, conversation_id: str, **kwargs: Any) -> Any:
        return self.call(
            "knowledgebase_document_status",
            document_key=document_key,
            conversation_id=conversation_id,
            **kwargs,
        )

    def knowledgebase_search(self, query: str, conversation_id: str, **kwargs: Any) -> Any:
        return self.call(
            "knowledgebase_search",
            query=query,
            conversation_id=conversation_id,
            **kwargs,
        )

    def artifact_put(
        self,
        filename: str,
        content_base64: str,
        content_type: str,
        conversation_id: str,
        **kwargs: Any,
    ) -> Any:
        return self.call(
            "artifact_put",
            filename=filename,
            content_base64=content_base64,
            content_type=content_type,
            conversation_id=conversation_id,
            **kwargs,
        )

    def artifact_get(self, content_hash: str, conversation_id: str, **kwargs: Any) -> Any:
        return self.call(
            "artifact_get",
            content_hash=content_hash,
            conversation_id=conversation_id,
            **kwargs,
        )

    def call_log(self) -> list[dict[str, Any]] | None:
        """Local REST call log, or None when the log is not available."""
        return fetch_call_log(self.url, self.token)

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        self._rpc(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "carryover", "version": "0.1.0"},
            },
        )
        self._notify("notifications/initialized")
        self._initialized = True

    def _headers(self) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        return headers

    def _post(self, body: dict[str, Any]) -> tuple[str, str]:
        data = json.dumps(body).encode("utf-8")
        request = urllib.request.Request(self.url, data=data, headers=self._headers(), method="POST")
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                raw = response.read().decode("utf-8", "replace")
                session_id = response.headers.get("Mcp-Session-Id")
                content_type = response.headers.get("Content-Type") or ""
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise MekoError(f"HTTP {exc.code}: {_redact(detail, self.token)[:500]}") from exc
        except urllib.error.URLError as exc:
            raise MekoError(f"cannot reach Meko at {self.url}: {exc.reason}") from exc
        if session_id:
            self._session_id = session_id
        if os.environ.get("CARRYOVER_DEBUG") == "1":
            print(_redact(raw, self.token), file=sys.stderr)
        return content_type, raw

    def _rpc(self, method: str, params: dict[str, Any]) -> Any:
        self._rpc_id += 1
        rpc_id = self._rpc_id
        content_type, raw = self._post(
            {"jsonrpc": "2.0", "id": rpc_id, "method": method, "params": params}
        )
        return _parse_rpc(raw, content_type, rpc_id, self.token)

    def _notify(self, method: str) -> None:
        content_type, raw = self._post({"jsonrpc": "2.0", "method": method})
        if raw.strip():
            _parse_rpc(raw, content_type, None, self.token)
