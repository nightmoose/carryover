"""Opt-in check against a running local Meko. Not part of the default suite."""

import json
import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CARRYOVER_LIVE") != "1",
    reason="set CARRYOVER_LIVE=1 to talk to local Meko",
)

from carryover.meko import MekoClient


def test_live_memory_roundtrip():
    client = MekoClient()
    marker = f"carryover-live-marker-{uuid.uuid4().hex}"
    name = f"carryover-live-{uuid.uuid4().hex[:8]}"
    datapack_id = None
    bootstrap_id = None
    try:
        bootstrap = client.conversation_create(
            agent_id="carryover-live",
            title="live bootstrap",
            session_id=f"carryover-live-boot-{marker}",
        )
        bootstrap_id = bootstrap["id"]
        created = client.datapack_create(name, conversation_id=bootstrap_id)
        datapack_id = created["datapack_id"]
        convo = client.conversation_create(
            agent_id="carryover-live",
            title="live session",
            datapack_id=datapack_id,
            session_id=f"carryover-live-{marker}",
        )
        convo_id = convo["id"]
        added = client.memory_add(
            f"{marker} prefers sha256 for email",
            conversation_id=convo_id,
            datapack_id=datapack_id,
            agent_id="carryover-live",
            metadata={"kind": "learning", "rule_ids": ["ORG-SEC-01"]},
        )
        assert added["results"][0]["id"]
        found = None
        for _ in range(5):
            found = client.context_search(
                query=marker,
                conversation_id=convo_id,
                datapack_id=datapack_id,
                limit=5,
            )
            if marker in json.dumps(found):
                break
        assert marker in json.dumps(found)
        client.conversation_add_message(
            conversation_id=convo_id,
            input="how should email be stored",
            output="hash it",
            agent_id="carryover-live",
            datapack_id=datapack_id,
            reasoning="because the marker memory says so",
            plan=["search", "record"],
            metadata={"kind": "decision", "files": [], "rule_ids": ["ORG-SEC-01"]},
        )
        got = client.conversation_get(
            convo_id,
            agent_id="carryover-live",
            datapack_id=datapack_id,
            include_messages=True,
        )
        assert "because the marker memory says so" in json.dumps(got)
    finally:
        if datapack_id and bootstrap_id:
            client.datapack_delete(datapack_id, conversation_id=bootstrap_id)
