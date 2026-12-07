import json
import os
import tempfile
import unittest
from unittest import mock

from checkpause.data import jsonio


class JsonIoTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def _path(self, name):
        return os.path.join(self._tmp.name, name)

    def test_corrupt_json_is_backed_up_and_returns_default(self):
        path = self._path("settings.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{broken")

        self.assertEqual(jsonio.read_json(path, {}), {})

        backups = [name for name in os.listdir(self._tmp.name) if ".corrupt-" in name]
        self.assertEqual(len(backups), 1)
        with open(os.path.join(self._tmp.name, backups[0]), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "{broken")

    def test_json_is_written_by_atomic_replace(self):
        path = self._path("profile.json")
        with mock.patch.object(jsonio.os, "replace", wraps=os.replace) as replace:
            jsonio.write_json_atomic(path, {"name": "Tester"})

        replace.assert_called_once_with(path + ".tmp", path)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), {"name": "Tester"})
        self.assertFalse(os.path.exists(path + ".tmp"))

    def test_failed_replace_keeps_the_existing_file_and_cleans_temp(self):
        path = self._path("profile.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("existing")

        with (
            mock.patch.object(jsonio.os, "replace", side_effect=OSError("replace failed")),
            self.assertRaises(OSError),
        ):
            jsonio.write_json_atomic(path, {"name": "Tester"})

        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "existing")
        self.assertFalse(os.path.exists(path + ".tmp"))

    def test_jsonl_skips_blank_and_malformed_lines(self):
        path = self._path("samples.jsonl")
        with open(path, "wb") as handle:
            handle.write(b'{"id": 1}\n')
            handle.write(b"{broken\n")
            handle.write(b"\xff\n")
            handle.write(b"\n")
            handle.write(b'{"id": 2}\n')

        self.assertEqual(jsonio.read_jsonl(path), [{"id": 1}, {"id": 2}])


if __name__ == "__main__":
    unittest.main()
