import json
import os
import tempfile
import unittest

from checkpause.data.chat_history import (
    CONVERSATION_LIMIT,
    append_chat_exchange,
    clear_chat_history,
    delete_chat_conversation,
    load_chat_history,
)


class ChatHistoryTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name

    def test_missing_file_is_empty(self):
        self.assertEqual(load_chat_history(self.dir), [])

    def test_first_exchange_creates_conversation(self):
        session_id = append_chat_exchange(
            None,
            "为什么这里要走 Bg5？",
            "因为要钉住骑士。",
            base_dir=self.dir,
            now="2026-12-26 14:30:00",
        )
        self.assertTrue(session_id)
        conversations = load_chat_history(self.dir)
        self.assertEqual(len(conversations), 1)
        conversation = conversations[0]
        self.assertEqual(conversation["id"], session_id)
        self.assertEqual(conversation["created_at"], "2026-12-26 14:30:00")
        self.assertEqual(conversation["updated_at"], "2026-12-26 14:30:00")
        self.assertEqual(
            [(m["role"], m["content"]) for m in conversation["messages"]],
            [("user", "为什么这里要走 Bg5？"), ("assistant", "因为要钉住骑士。")],
        )

    def test_followup_reuses_conversation_and_moves_it_to_front(self):
        first = append_chat_exchange(None, "Q1", "A1", base_dir=self.dir, now="t1")
        other = append_chat_exchange(None, "Q0", "A0", base_dir=self.dir, now="t2")
        again = append_chat_exchange(first, "Q2", "A2", base_dir=self.dir, now="t3")
        self.assertEqual(again, first)
        conversations = load_chat_history(self.dir)
        self.assertEqual([c["id"] for c in conversations], [first, other])
        self.assertEqual(
            [m["content"] for m in conversations[0]["messages"]], ["Q1", "A1", "Q2", "A2"]
        )
        self.assertEqual(conversations[0]["updated_at"], "t3")
        self.assertEqual(conversations[0]["created_at"], "t1")

    def test_incomplete_or_empty_exchanges_are_not_written(self):
        self.assertIsNone(append_chat_exchange(None, "", "answer", base_dir=self.dir))
        self.assertIsNone(append_chat_exchange(None, "question", "   ", base_dir=self.dir))
        self.assertIsNone(append_chat_exchange(None, None, "answer", base_dir=self.dir))
        self.assertEqual(load_chat_history(self.dir), [])

    def test_stored_file_contains_only_conversation_messages(self):
        append_chat_exchange(None, "Q", "A", base_dir=self.dir)
        path = os.path.join(self.dir, "chat_history.json")
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
        self.assertEqual(set(raw), {"version", "conversations"})
        messages = raw["conversations"][0]["messages"]
        self.assertEqual(
            set(messages[0]),
            {"role", "content", "at"},
        )
        self.assertNotIn("system", [m["role"] for m in messages])

    def test_delete_single_and_clear_all(self):
        first = append_chat_exchange(None, "Q1", "A1", base_dir=self.dir)
        second = append_chat_exchange(None, "Q2", "A2", base_dir=self.dir)
        self.assertTrue(delete_chat_conversation(first, self.dir))
        self.assertFalse(delete_chat_conversation(first, self.dir))
        remaining = load_chat_history(self.dir)
        self.assertEqual([c["id"] for c in remaining], [second])
        self.assertTrue(clear_chat_history(self.dir))
        self.assertEqual(load_chat_history(self.dir), [])

    def test_corrupt_file_and_incomplete_tail_are_tolerated(self):
        path = os.path.join(self.dir, "chat_history.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{bad")
        self.assertEqual(load_chat_history(self.dir), [])

        with open(path, "w", encoding="utf-8") as handle:
            handle.write(
                json.dumps(
                    {
                        "version": 1,
                        "conversations": [
                            {
                                "id": "keep",
                                "messages": [
                                    {"role": "system", "content": "hidden"},
                                    {"role": "user", "content": "Q"},
                                    {"role": "assistant", "content": "A"},
                                    {"role": "user", "content": "unanswered"},
                                ],
                            },
                            {"id": "", "messages": []},
                            {"id": "empty", "messages": [{"role": "user", "content": "Q"}]},
                        ],
                    }
                )
            )
        conversations = load_chat_history(self.dir)
        self.assertEqual(len(conversations), 1)
        self.assertEqual(
            [(m["role"], m["content"]) for m in conversations[0]["messages"]],
            [("user", "Q"), ("assistant", "A")],
        )

    def test_conversation_cap_keeps_newest(self):
        for index in range(CONVERSATION_LIMIT + 2):
            append_chat_exchange(
                None, f"Q{index}", f"A{index}", base_dir=self.dir, now=f"t{index:03d}"
            )
        conversations = load_chat_history(self.dir)
        self.assertEqual(len(conversations), CONVERSATION_LIMIT)
        self.assertEqual(conversations[0]["messages"][0]["content"], f"Q{CONVERSATION_LIMIT + 1}")
        self.assertNotIn("Q0", [c["messages"][0]["content"] for c in conversations])


if __name__ == "__main__":
    unittest.main()
