from PySide6.QtWidgets import (
    QFileDialog,
    QMessageBox,
)

from checkpause.data.puzzles import (
    delete_collection,
    puzzle_key,
    solved_keys,
)
from checkpause.gui.pages.puzzle.shared import _collection_name
from checkpause.gui.workers import PuzzleImportWorker
from checkpause.i18n import t


class LibraryActionsMixin:
    """Collection selection, import, and delete actions."""

    def _select_collection(self, collection_id):
        collection = self._find_collection(collection_id)
        self._library_collection = collection
        if collection is None:
            self._library_index = 0
        else:
            solved = solved_keys(collection)
            self._library_index = 0
            for index, puzzle in collection.iter_from():
                if puzzle_key(puzzle) not in solved:
                    self._library_index = index
                    break
        self._refresh_library()

    def _refresh_library(self):
        if self._library_collection is not None:
            current = self._find_collection(self._library_collection.id)
            self._library_collection = current
            if current is not None and current.count:
                self._library_index = max(0, min(self._library_index, current.count - 1))
        self._library.set_current(self._library_collection, self._library_index)

    def _browse(self, delta):
        collection = self._library_collection
        if collection is None or not collection.count:
            return
        self._library_index = max(0, min(self._library_index + delta, collection.count - 1))
        self._refresh_library()

    def _jump(self, value):
        collection = self._library_collection
        if collection is None or not collection.count:
            return
        self._library_index = max(0, min(int(value) - 1, collection.count - 1))
        self._refresh_library()

    def _choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            t("puzzle_import_title", self._language),
            "",
            t("puzzle_import_filter", self._language),
        )
        if path:
            self._start_import(path)

    def _start_import(self, path):
        if self._import_worker is not None and self._import_worker.isRunning():
            return
        self._library.set_import_enabled(False)
        self._library.set_status(t("puzzle_status_loading", self._language))
        self._import_worker = PuzzleImportWorker(path, parent=self)
        self._import_worker.progress.connect(self._on_import_progress)
        self._import_worker.done.connect(self._on_import_done)
        self._import_worker.failed.connect(self._on_import_failed)
        self._import_worker.finished.connect(self._on_import_finished)
        self._import_worker.start()

    def _on_import_progress(self, count):
        self._library.set_status(t("puzzle_status_importing", self._language, count=count))

    def _on_import_done(self, meta):
        self._library.set_status(
            t(
                "puzzle_status_imported",
                self._language,
                count=meta.get("count", 0),
            )
        )
        self.refresh_collections(select_id=meta.get("id"))

    def _on_import_failed(self, code, detail):
        key = "puzzle_import_error_" + (code or "read_error")
        if code == "read_error" and detail:
            message = t(key, self._language, error=detail)
        else:
            message = t(key, self._language)
        self._library.set_status(message)

    def _on_import_finished(self):
        self._library.set_import_enabled(True)
        worker = self._import_worker
        self._import_worker = None
        if worker is not None:
            worker.deleteLater()

    def _delete_collection(self, collection_id):
        collection = self._find_collection(collection_id)
        if collection is None:
            return
        answer = QMessageBox.question(
            self,
            t("puzzle_delete_title", self._language),
            t(
                "puzzle_delete_text",
                self._language,
                name=_collection_name(collection, self._language),
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        delete_collection(collection_id)
        if self._collection is not None and self._collection.id == collection_id:
            self._collection = None
            self._puzzle = None
            self._session = None
        if self._library_collection is not None and self._library_collection.id == collection_id:
            self._library_collection = None
            self._library_index = 0
        self.refresh_collections()
        self._library.set_status("")
