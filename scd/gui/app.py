"""Entry point for the desktop app."""
import sys
from pathlib import Path


def main() -> int:
    from PySide6.QtWidgets import QApplication
    from scd import APP_NAME
    from scd.gui.main_window import MainWindow
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    w = MainWindow()
    if len(sys.argv) > 1 and Path(sys.argv[1]).suffix == ".sbd":
        w.open_project(Path(sys.argv[1]))
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
