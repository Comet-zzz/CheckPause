import os
import sys

from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from checkpause.resources import resource_path


def _icon_path():
    if sys.platform == "darwin":
        icns = resource_path("assets", "app.icns")
        if os.path.isfile(icns):
            return icns
    return resource_path("assets", "app.ico")


def _center_window(window):
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return
    frame = window.frameGeometry()
    frame.moveCenter(screen.availableGeometry().center())
    window.move(frame.topLeft())


def main(argv=None):
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("CheckPause")
    app.setWindowIcon(QIcon(_icon_path()))

    try:
        from checkpause.gui.main_window import MainWindow
    except Exception as exc:
        QMessageBox.critical(None, "CheckPause", str(exc))
        return 1

    window = MainWindow()
    _center_window(window)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
