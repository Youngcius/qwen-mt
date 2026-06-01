#!/usr/bin/env python
import re
import sys
from pathlib import Path
from typing import Optional

import PySide6
from openai import OpenAI
from PySide6.QtCore import QCoreApplication, QObject, Qt, QThread, Signal, Slot
from PySide6.QtGui import QFont, QIcon, QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)


APP_NAME = "QwenTrans"
APP_ID = "com.qwentrans.app"
DASHSCOPE_API_KEY = "sk-9de873df40534a9fb42e60efb2a7e02b"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
MODEL = "qwen-mt-plus"
EDITOR_FONT_POINT_SIZE = 12
UI_FONT_POINT_SIZE = 11
APP_ICON_FILENAMES = ("favicon.png", "favicon.ico")

CHINESE_PATTERN = re.compile(r"[\u4e00-\u9fff]+")


def configure_qt_plugins() -> None:
    frozen_base = Path(getattr(sys, "_MEIPASS", ""))
    plugin_paths = [
        Path(PySide6.__file__).resolve().parent / "plugins",
        frozen_base / "PySide6" / "Qt" / "plugins",
        frozen_base / "PySide6" / "plugins",
    ]
    for plugin_path in plugin_paths:
        if plugin_path.exists():
            QCoreApplication.addLibraryPath(str(plugin_path))


def configure_windows_app_id() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass


def resource_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent


def app_icon_path() -> Optional[Path]:
    app_dir = resource_base_dir()
    for filename in APP_ICON_FILENAMES:
        path = app_dir / filename
        if path.exists():
            return path
    return None


def load_app_icon() -> QIcon:
    path = app_icon_path()
    if path is None:
        return QIcon()
    return QIcon(str(path))


def detect_language(text: str) -> str:
    return "Chinese" if CHINESE_PATTERN.search(text) else "English"


def target_language_for(source_language: str) -> str:
    return "English" if source_language == "Chinese" else "Chinese"


def translate_shortcut_label() -> str:
    return "Cmd+Enter" if sys.platform == "darwin" else "Ctrl+Enter"


def translate_shortcut_sequences() -> list[QKeySequence]:
    # In Qt shortcut strings on macOS, "Ctrl" maps to the Command key.
    modifier = "Ctrl"
    return [
        QKeySequence(f"{modifier}+Return"),
        QKeySequence(f"{modifier}+Enter"),
    ]


class TranslationWorker(QObject):
    succeeded = Signal(str, str, str)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, text: str, source_language: str, target_language: str) -> None:
        super().__init__()
        self.text = text
        self.source_language = source_language
        self.target_language = target_language

    @Slot()
    def run(self) -> None:
        try:
            client = OpenAI(
                api_key=DASHSCOPE_API_KEY,
                base_url=BASE_URL,
            )
            completion = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": self.text}],
                extra_body={
                    "translation_options": {
                        "source_lang": self.source_language,
                        "target_lang": self.target_language,
                    }
                },
            )
            translated_text = completion.choices[0].message.content or ""
            if not translated_text.strip():
                raise RuntimeError("The translation response was empty.")
            self.succeeded.emit(
                translated_text,
                self.source_language,
                self.target_language,
            )
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()


class TranslatorWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self._thread: Optional[QThread] = None
        self._worker: Optional[TranslationWorker] = None

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(load_app_icon())
        self.resize(1100, 700)

        self.input_edit = QPlainTextEdit()
        self.input_edit.setPlaceholderText("Enter text to translate...")

        self.output_edit = QPlainTextEdit()
        self.output_edit.setPlaceholderText("Translation will appear here.")
        self.output_edit.setReadOnly(True)

        editor_font = QFont()
        editor_font.setPointSize(EDITOR_FONT_POINT_SIZE)
        self.input_edit.setFont(editor_font)
        self.output_edit.setFont(editor_font)

        self.translate_button = QPushButton(
            f"Translate ({translate_shortcut_label()})"
        )
        self.translate_button.clicked.connect(self.translate)

        self.copy_button = QPushButton("Copy")
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy_translation)

        self.clear_button = QPushButton("Clear (Esc)")
        self.clear_button.clicked.connect(self.clear_fields)

        controls = QHBoxLayout()
        controls.addWidget(self.translate_button)
        controls.addWidget(self.copy_button)
        controls.addWidget(self.clear_button)
        controls.addStretch(1)

        self.translate_shortcuts = []
        for sequence in translate_shortcut_sequences():
            shortcut = QShortcut(sequence, self)
            shortcut.activated.connect(self.translate)
            self.translate_shortcuts.append(shortcut)

        self.clear_shortcut = QShortcut(QKeySequence(Qt.Key_Escape), self)
        self.clear_shortcut.activated.connect(self.clear_fields)

        if sys.platform == "darwin":
            self.delete_to_line_start_shortcut = QShortcut(
                QKeySequence("Ctrl+Backspace"),
                self.input_edit,
            )
            self.delete_to_line_start_shortcut.setContext(Qt.WidgetShortcut)
            self.delete_to_line_start_shortcut.activated.connect(
                self.delete_input_to_line_start
            )

        source_layout = QVBoxLayout()
        source_layout.setContentsMargins(0, 0, 0, 0)
        source_layout.addWidget(QLabel("Source"))
        source_layout.addWidget(self.input_edit, 1)

        source_widget = QWidget()
        source_widget.setLayout(source_layout)

        translation_layout = QVBoxLayout()
        translation_layout.setContentsMargins(0, 0, 0, 0)
        translation_layout.addWidget(QLabel("Translation"))
        translation_layout.addWidget(self.output_edit, 1)

        translation_widget = QWidget()
        translation_widget.setLayout(translation_layout)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(source_widget)
        splitter.addWidget(translation_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)

        layout = QVBoxLayout()
        layout.addLayout(controls)
        layout.addWidget(splitter, 1)

        central_widget = QWidget()
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

        self.statusBar().showMessage("Ready")
        self.output_edit.textChanged.connect(self.update_copy_button)

    @Slot()
    def translate(self) -> None:
        text = self.input_edit.toPlainText().strip()
        if not text:
            self.statusBar().showMessage("Enter text to translate.")
            return

        source_language = detect_language(text)
        target_language = target_language_for(source_language)
        self.set_busy(True)
        self.output_edit.clear()
        self.statusBar().showMessage(
            f"{source_language} -> {target_language}: Translating..."
        )

        self._thread = QThread(self)
        self._worker = TranslationWorker(text, source_language, target_language)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.succeeded.connect(self.handle_success)
        self._worker.failed.connect(self.handle_failure)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self.handle_finished)

        self._thread.start()

    @Slot(str, str, str)
    def handle_success(
        self,
        translated_text: str,
        source_language: str,
        target_language: str,
    ) -> None:
        self.output_edit.setPlainText(translated_text)
        self.statusBar().showMessage(
            f"{source_language} -> {target_language}: Done"
        )

    @Slot(str)
    def handle_failure(self, error_message: str) -> None:
        self.statusBar().showMessage(f"Translation failed: {error_message}")

    @Slot()
    def handle_finished(self) -> None:
        self._thread = None
        self._worker = None
        self.set_busy(False)

    @Slot()
    def copy_translation(self) -> None:
        translated_text = self.output_edit.toPlainText()
        if not translated_text:
            self.statusBar().showMessage("Nothing to copy.")
            return
        QApplication.clipboard().setText(translated_text)
        self.statusBar().showMessage("Translation copied.")

    @Slot()
    def clear_fields(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self.statusBar().showMessage(
                "Wait for the current translation to finish before clearing."
            )
            return
        self.input_edit.clear()
        self.output_edit.clear()
        self.statusBar().showMessage("Ready")

    @Slot()
    def delete_input_to_line_start(self) -> None:
        if self.input_edit.isReadOnly():
            return
        cursor = self.input_edit.textCursor()
        if cursor.hasSelection():
            cursor.removeSelectedText()
        else:
            cursor.movePosition(
                QTextCursor.StartOfLine,
                QTextCursor.KeepAnchor,
            )
            cursor.removeSelectedText()
        self.input_edit.setTextCursor(cursor)

    @Slot()
    def update_copy_button(self) -> None:
        self.copy_button.setEnabled(bool(self.output_edit.toPlainText().strip()))

    def set_busy(self, is_busy: bool) -> None:
        self.translate_button.setEnabled(not is_busy)
        self.clear_button.setEnabled(not is_busy)
        self.input_edit.setReadOnly(is_busy)
        if is_busy:
            QApplication.setOverrideCursor(Qt.WaitCursor)
        else:
            QApplication.restoreOverrideCursor()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._thread is not None and self._thread.isRunning():
            event.ignore()
            self.statusBar().showMessage(
                "Wait for the current translation to finish before closing."
            )
            return
        super().closeEvent(event)


def main() -> int:
    configure_windows_app_id()
    configure_qt_plugins()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app_icon = load_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)
    app_font = app.font()
    app_font.setPointSize(UI_FONT_POINT_SIZE)
    app.setFont(app_font)
    window = TranslatorWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
