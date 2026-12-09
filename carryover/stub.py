"""OFFLINE STUB — a test double for unit tests only. It is not Meko and is never used by the demo."""

from __future__ import annotations

import base64
import hashlib
import re
import uuid
from pathlib import Path
from typing import Any

from carryover.meko import MekoError


def _score(query: str, text: str) -> float:
    terms = [word for word in re.findall(r"[a-z0-9_]+", query.lower()) if len(word) > 2]
    if not terms:
        return 0.0
    haystack = text.lower()
    hits = sum(1 for term in terms if term in haystack)
    return hits / len(terms)


class OfflineStub:
    """In-memory `call(tool, **args)` double with the payload keys local Meko returns."""

    def __init__(self) -> None:
        self.datapacks: dict[str, dict[str, Any]] = {}
        self.conversations: dict[str, dict[str, Any]] = {}
        self.sessions: dict[str, str] = {}
        self.memories: dict[str, dict[str, Any]] = {}
        self.documents: dict[tuple[str, str], dict[str, Any]] = {}
        self.artifacts: dict[str, dict[str, Any]] = {}
        self.force_indexing_once = False
        self.hide_from_list = False
        self._seq = 0

    def call(self, tool: str, **args: Any) -> Any:
        method = getattr(self, f"_tool_{tool}", None)
        if method is None:
            raise MekoError(f"unknown tool {tool}")
        return method(**args)

    def _next(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}-{self._seq}"

    def _need_conversation(self, conversation_id: str | None) -> dict[str, Any]:
        if not conversation_id:
            raise MekoError(
                "Pass conversation_id from the stored chat (conversation_create / add_message)."
            )
        convo = self.conversations.get(conversation_id)
        if convo is None:
            raise MekoError(f"unknown conversation {conversation_id}")
        return convo

    def _need_datapack(self, datapack_id: str | None) -> dict[str, Any]:
        if not datapack_id or datapack_id not in self.datapacks:
            raise MekoError(f"unknown datapack {datapack_id}")
        return self.datapacks[datapack_id]

    def _tool_conversation_create(
        self,
        agent_id: str | None = None,
        title: str | None = None,
        datapack_id: str | None = None,
        session_id: str | None = None,
        metadata: Any = None,
        **_: Any,
    ) -> dict[str, Any]:
        if session_id and session_id in self.sessions:
            return self._public_conversation(self.conversations[self.sessions[session_id]])
        convo_id = uuid.uuid4().hex
        record = {
            "id": convo_id,
            "agent_id": agent_id or "meko_agent",
            "title": title or "",
            "datapack_id": datapack_id,
            "session_id": session_id,
            "metadata": metadata or {},
            "messages": [],
        }
        self.conversations[convo_id] = record
        if session_id:
            self.sessions[session_id] = convo_id
        return self._public_conversation(record)

    def _public_conversation(self, record: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": record["id"],
            "agent_id": record["agent_id"],
            "title": record["title"],
            "metadata": record["metadata"],
            "run_id": None,
            "app_id": None,
        }

    def _tool_datapack_list(
        self,
        conversation_id: str | None = None,
        query: str = "",
        limit: int = 0,
        **_: Any,
    ) -> list[dict[str, Any]]:
        self._need_conversation(conversation_id)
        rows = []
        if self.hide_from_list:
            return []
        for pack in self.datapacks.values():
            if query and query not in pack["name"]:
                continue
            rows.append(
                {
                    "datapack_id": pack["datapack_id"],
                    "datapack_name": pack["name"],
                    "description": pack["description"],
                }
            )
        if limit:
            rows = rows[:limit]
        return rows

    def _tool_datapack_search(
        self,
        conversation_id: str | None = None,
        query: str = "",
        limit: int = 0,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        rows = []
        for pack in self.datapacks.values():
            if query and query not in pack["name"] and query != pack["datapack_id"]:
                continue
            rows.append(
                {
                    "datapack_id": pack["datapack_id"],
                    "datapack_name": pack["name"],
                    "description": pack["description"],
                }
            )
        if limit:
            rows = rows[:limit]
        return {"datapacks": rows, "has_more": False, "next_cursor": ""}

    def _tool_datapack_create(
        self,
        name: str,
        conversation_id: str | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        if any(pack["name"] == name for pack in self.datapacks.values()):
            raise MekoError(f"datapack name already exists: {name}")
        datapack_id = str(uuid.uuid4())
        self.datapacks[datapack_id] = {
            "datapack_id": datapack_id,
            "name": name,
            "description": "",
        }
        return {"datapack_id": datapack_id, "name": name, "agent_id": "meko_agent"}

    def _tool_datapack_update(
        self,
        datapack_id: str,
        conversation_id: str | None = None,
        description: str | None = None,
        name: str | None = None,
        **_: Any,
    ) -> dict[str, str]:
        self._need_conversation(conversation_id)
        pack = self._need_datapack(datapack_id)
        if description is not None:
            pack["description"] = description
        if name:
            pack["name"] = name
        return {"message": "datapack updated"}

    def _tool_datapack_describe(
        self,
        conversation_id: str | None = None,
        datapack_id: str | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        pack = self._need_datapack(datapack_id)
        memories = [m for m in self.memories.values() if m["datapack_id"] == datapack_id]
        return {
            "datapack_id": pack["datapack_id"],
            "datapack_name": pack["name"],
            "description": pack["description"],
            "memory_count": sum(1 for m in memories if not m["promoted"]),
            "collective_memory_count": sum(1 for m in memories if m["promoted"]),
            "conversation_count": sum(
                1 for c in self.conversations.values() if c.get("datapack_id") == datapack_id
            ),
        }

    def _tool_datapack_delete(
        self,
        datapack_id: str,
        conversation_id: str | None = None,
        **_: Any,
    ) -> dict[str, str]:
        self._need_conversation(conversation_id)
        self._need_datapack(datapack_id)
        del self.datapacks[datapack_id]
        self.memories = {k: v for k, v in self.memories.items() if v["datapack_id"] != datapack_id}
        self.documents = {k: v for k, v in self.documents.items() if k[0] != datapack_id}
        return {"message": "datapack deleted"}

    def _tool_datapack_metrics(
        self,
        conversation_id: str | None = None,
        datapack_id: str | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        pack = self._need_datapack(datapack_id)
        return {
            "datapack_id": pack["datapack_id"],
            "datapack_name": pack["name"],
            "context_size": {"tokens": 0, "knowledge": {"count": 0, "tokens": 0}},
            "context_efficiency": {"tokens_sent": 0, "tokens_saved": 0, "saved_pct": None},
            "context_relevance": {"relevant_pct": None, "high": 0, "mid": 0, "low": 0},
            "searches": 0,
        }

    def _tool_memory_add(
        self,
        text: str,
        conversation_id: str,
        datapack_id: str | None = None,
        agent_id: str | None = None,
        metadata: Any = None,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        self._need_datapack(datapack_id)
        parsed_meta = metadata
        if isinstance(metadata, str):
            import json

            try:
                parsed_meta = json.loads(metadata)
            except json.JSONDecodeError:
                parsed_meta = {"raw": metadata}
        memory_id = str(uuid.uuid4())
        self.memories[memory_id] = {
            "id": memory_id,
            "data": text,
            "memory": text,
            "agent_id": agent_id or "meko_agent",
            "conversation_id": conversation_id,
            "datapack_id": datapack_id,
            "metadata": parsed_meta or {},
            "promoted": False,
        }
        return {"results": [{"id": memory_id, "memory": text, "event": "ADD"}]}

    def _tool_memory_get_all(
        self,
        conversation_id: str,
        datapack_id: str | None = None,
        promoted: bool = False,
        agent_id: str | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        self._need_datapack(datapack_id)
        rows = [
            self._public_memory(m)
            for m in self.memories.values()
            if m["datapack_id"] == datapack_id and bool(m["promoted"]) is bool(promoted)
        ]
        rows = rows[:20]
        if promoted:
            return {"promoted_memories": rows, "total": len(rows), "page": 1, "page_size": 20}
        return {"memories": rows, "total": len(rows), "page": 1, "page_size": 20}

    def _public_memory(self, record: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": record["id"],
            "data": record["data"],
            "memory": record["memory"],
            "agent_id": record["agent_id"],
            "conversation_id": record["conversation_id"],
            "metadata": record.get("metadata") or {},
            "promoted": record["promoted"],
        }

    def _tool_memory_promote(
        self,
        conversation_id: str,
        memory_ids: list[str],
        datapack_id: str | None = None,
        agent_id: str | None = None,
        **_: Any,
    ) -> dict[str, list[str]]:
        self._need_conversation(conversation_id)
        self._need_datapack(datapack_id)
        inserted: list[str] = []
        missing: list[str] = []
        for memory_id in memory_ids:
            record = self.memories.get(memory_id)
            if record is None or record["datapack_id"] != datapack_id:
                missing.append(memory_id)
                continue
            record["promoted"] = True
            inserted.append(memory_id)
        return {"inserted_ids": inserted, "updated_ids": [], "not_found_ids": missing}

    def _tool_memory_search(
        self,
        query: str,
        conversation_id: str,
        datapack_id: str | None = None,
        limit: int = 10,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        self._need_datapack(datapack_id)
        hits = []
        for record in self.memories.values():
            if record["datapack_id"] != datapack_id or record["promoted"]:
                continue
            score = _score(query, record["data"])
            if score <= 0:
                continue
            hits.append(
                {
                    "id": record["id"],
                    "memory": record["data"],
                    "metadata": record.get("metadata") or {},
                    "score": score,
                    "agent_id": record["agent_id"],
                }
            )
        hits.sort(key=lambda item: item["score"], reverse=True)
        return {"results": hits[:limit]}

    def _tool_context_search(
        self,
        query: str,
        conversation_id: str,
        datapack_id: str | None = None,
        limit: int = 10,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        self._need_datapack(datapack_id)
        memory_hits = self._tool_memory_search(
            query=query,
            conversation_id=conversation_id,
            datapack_id=datapack_id,
            limit=limit,
        )["results"]
        knowledge_hits = []
        for record in self.memories.values():
            if record["datapack_id"] != datapack_id or not record["promoted"]:
                continue
            score = _score(query, record["data"])
            if score <= 0:
                continue
            knowledge_hits.append(
                {
                    "chunk_text": record["data"],
                    "metadata_filters": {"source": "memory", "memory_id": record["id"]},
                    "rerank_score": score,
                }
            )
        for doc in self.documents.values():
            if doc["datapack_id"] != datapack_id:
                continue
            score = _score(query, doc["text"])
            if score <= 0:
                continue
            knowledge_hits.append(
                {
                    "chunk_text": doc["text"],
                    "document_id": doc["document_key"],
                    "rerank_score": score,
                }
            )
        knowledge_hits.sort(key=lambda item: item["rerank_score"], reverse=True)
        return {
            "results": {
                "knowledge_base": knowledge_hits[:limit],
                "memory": memory_hits,
                "conversation": {"hits": [], "thread": []},
            }
        }

    def _tool_knowledgebase_upload_file(
        self,
        path: str,
        conversation_id: str,
        datapack_id: str | None = None,
        agent_id: str | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        self._need_datapack(datapack_id)
        file_path = Path(path)
        if not file_path.is_file():
            raise MekoError(f"file not found: {path}")
        data = file_path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        key = (datapack_id or "", digest)
        filename = file_path.name
        document_key = f"{datapack_id}/{digest}/{filename}"
        if key in self.documents:
            doc = self.documents[key]
            return {
                "already_uploaded": True,
                "document_key": doc["document_key"],
                "filename": filename,
                "state": "completed",
                "datapack_id": datapack_id,
            }
        text = data.decode("utf-8", "replace")
        self.documents[key] = {
            "datapack_id": datapack_id,
            "document_key": document_key,
            "filename": filename,
            "text": text,
            "polls": 0,
        }
        state = "indexing" if self.force_indexing_once else "completed"
        return {
            "already_uploaded": False,
            "document_key": document_key,
            "filename": filename,
            "state": state,
            "datapack_id": datapack_id,
        }

    def _tool_knowledgebase_document_status(
        self,
        document_key: str,
        conversation_id: str,
        datapack_id: str | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        doc = next((item for item in self.documents.values() if item["document_key"] == document_key), None)
        if doc is None:
            raise MekoError(f"unknown document {document_key}")
        doc["polls"] = int(doc.get("polls") or 0) + 1
        state = "indexing" if self.force_indexing_once and doc["polls"] == 1 else "completed"
        return {
            "document_key": document_key,
            "filename": doc["filename"],
            "state": state,
            "message": "The file is indexed and searchable." if state == "completed" else "indexing",
        }

    def _tool_knowledgebase_search(
        self,
        query: str,
        conversation_id: str,
        datapack_id: str | None = None,
        limit: int = 10,
        **_: Any,
    ) -> dict[str, Any]:
        found = self._tool_context_search(
            query=query,
            conversation_id=conversation_id,
            datapack_id=datapack_id,
            limit=limit,
        )
        rows = found["results"]["knowledge_base"]
        return {"results": rows, "count": len(rows)}

    def _tool_conversation_add_message(
        self,
        conversation_id: str,
        input: str,
        output: str,
        agent_id: str | None = None,
        reasoning: str | None = None,
        plan: list[str] | None = None,
        metadata: Any = None,
        datapack_id: str | None = None,
        **_: Any,
    ) -> dict[str, str]:
        convo = self._need_conversation(conversation_id)
        if agent_id and agent_id != convo["agent_id"]:
            raise MekoError(
                f"Conversation {conversation_id} belongs to another agent, not {agent_id!r}."
            )
        parsed = metadata
        if isinstance(metadata, str):
            import json

            try:
                parsed = json.loads(metadata)
            except json.JSONDecodeError:
                parsed = {"raw": metadata}
        message_id = uuid.uuid4().hex
        convo["messages"].append(
            {
                "message_id": message_id,
                "conversation_id": conversation_id,
                "input": input,
                "output": output,
                "reasoning": reasoning,
                "plan": list(plan or []),
                "metadata": parsed or {},
            }
        )
        return {"status": "accepted", "message_id": message_id, "conversation_id": conversation_id}

    def _tool_conversation_list(
        self,
        datapack_id: str | None = None,
        conversation_id: str | None = None,
        limit: int = 20,
        offset: int = 0,
        **_: Any,
    ) -> dict[str, Any]:
        if conversation_id:
            self._need_conversation(conversation_id)
        rows = []
        for convo in self.conversations.values():
            if datapack_id and convo.get("datapack_id") != datapack_id:
                continue
            public = self._public_conversation(convo)
            public["message_count"] = len(convo["messages"])
            rows.append(public)
        page = rows[offset : offset + limit]
        return {"conversations": page, "limit": limit, "offset": offset, "has_more": offset + limit < len(rows)}

    def _tool_conversation_get(
        self,
        conversation_id: str,
        agent_id: str | None = None,
        include_messages: bool = False,
        datapack_id: str | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        convo = self._need_conversation(conversation_id)
        if agent_id and agent_id != convo["agent_id"]:
            raise MekoError(
                f"Conversation {conversation_id} belongs to another agent, not {agent_id!r}."
            )
        payload = self._public_conversation(convo)
        payload["message_count"] = len(convo["messages"])
        if include_messages:
            payload["messages"] = list(convo["messages"])
        return payload

    def _tool_memory_get_by_id(
        self,
        memory_id: str,
        conversation_id: str,
        datapack_id: str | None = None,
        agent_id: str | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        record = self.memories.get(memory_id)
        if record is None or (datapack_id and record["datapack_id"] != datapack_id):
            raise MekoError(f"No memory found with id {memory_id}.")
        if record["promoted"]:
            # Local Meko removes promoted memories from memory_get_by_id.
            raise MekoError(f"No memory found with id {memory_id}.")
        return {
            "id": record["id"],
            "memory": record["data"],
            "metadata": record.get("metadata") or {},
            "agent_id": record["agent_id"],
            "conversation_id": record["conversation_id"],
            "created_at": record.get("created_at"),
        }

    def _tool_artifact_put(
        self,
        filename: str,
        content_base64: str,
        content_type: str,
        conversation_id: str,
        datapack_id: str | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        raw = base64.b64decode(content_base64)
        digest = hashlib.sha256(raw).hexdigest()
        self.artifacts[digest] = {
            "content_hash": digest,
            "filename": filename,
            "content_type": content_type,
            "content_base64": content_base64,
            "size_bytes": len(raw),
            "datapack_id": datapack_id,
        }
        return {
            "content_hash": digest,
            "filename": filename,
            "content_type": content_type,
            "size_bytes": len(raw),
        }

    def _tool_artifact_get(
        self,
        content_hash: str,
        conversation_id: str,
        **_: Any,
    ) -> dict[str, Any]:
        self._need_conversation(conversation_id)
        artifact = self.artifacts.get(content_hash)
        if artifact is None:
            raise MekoError(f"unknown artifact {content_hash}")
        return dict(artifact)
