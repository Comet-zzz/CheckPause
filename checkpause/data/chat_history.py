import os
import uuid
from datetime import datetime

from checkpause.data.jsonio import read_json, write_json_atomic
from checkpause.data.paths import DATA_DIR

_FILE_NAME = "chat_history.json"
_VERSION = 1
CONVERSATION_LIMIT = 50
MESSAGE_LIMIT = 100


def _path(base_dir=None):
    base = DATA_DIR if base_dir is None else base_dir
    return os.path.join(base, _FILE_NAME)


def _normalize_message(raw):
    if not isinstance(raw, dict):
        return None
    role = raw.get("role")
    content = raw.get("content")
    if role not in ("user", "assistant") or not isinstance(content, str) or not content:
        return None
    return {
        "role": role,
        "content": content,
        "at": str(raw.get("at") or ""),
    }


def _normalize_conversation(raw):
    if not isinstance(raw, dict):
        return None
    session_id = raw.get("id")
    if not isinstance(session_id, str) or not session_id:
        return None
    raw_messages = raw.get("messages")
    if not isinstance(raw_messages, list):
        return None
    messages = []
    for entry in raw_messages:
        message = _normalize_message(entry)
        if message is not None:
            messages.append(message)
    while messages and messages[-1]["role"] != "assistant":
        messages.pop()
    if not messages:
        return None
    created_at = str(raw.get("created_at") or messages[0]["at"] or "")
    updated_at = str(raw.get("updated_at") or messages[-1]["at"] or created_at)
    return {
        "id": session_id,
        "created_at": created_at,
        "updated_at": updated_at,
        "messages": messages[-MESSAGE_LIMIT:],
    }


def load_chat_history(base_dir=None):
    raw = read_json(_path(base_dir), {})
    if not isinstance(raw, dict):
        return []
    conversations = []
    stored = raw.get("conversations")
    if not isinstance(stored, list):
        return []
    for entry in stored:
        conversation = _normalize_conversation(entry)
        if conversation is not None:
            conversations.append(conversation)
        if len(conversations) >= CONVERSATION_LIMIT:
            break
    return conversations


def _write_conversations(conversations, base_dir=None):
    path = _path(base_dir)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_json_atomic(path, {"version": _VERSION, "conversations": conversations})
    except OSError:
        return False
    return True


def append_chat_exchange(session_id, question, answer, base_dir=None, now=None):
    if not isinstance(question, str) or not question.strip():
        return None
    if not isinstance(answer, str) or not answer.strip():
        return None
    stamp = now or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conversations = load_chat_history(base_dir)
    existing = None
    if session_id:
        for conversation in conversations:
            if conversation["id"] == session_id:
                existing = conversation
                break
    if existing is None:
        existing = {
            "id": uuid.uuid4().hex[:12],
            "created_at": stamp,
            "updated_at": stamp,
            "messages": [],
        }
    existing["messages"] = (
        existing["messages"]
        + [
            {"role": "user", "content": question, "at": stamp},
            {"role": "assistant", "content": answer, "at": stamp},
        ]
    )[-MESSAGE_LIMIT:]
    existing["updated_at"] = stamp
    conversations = [existing] + [
        conversation for conversation in conversations if conversation["id"] != existing["id"]
    ]
    conversations = conversations[:CONVERSATION_LIMIT]
    if not _write_conversations(conversations, base_dir):
        return None
    return existing["id"]


def delete_chat_conversation(session_id, base_dir=None):
    if not session_id:
        return False
    conversations = load_chat_history(base_dir)
    remaining = [conversation for conversation in conversations if conversation["id"] != session_id]
    if len(remaining) == len(conversations):
        return False
    return _write_conversations(remaining, base_dir)


def clear_chat_history(base_dir=None):
    return _write_conversations([], base_dir)
