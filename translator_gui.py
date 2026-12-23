#!/usr/bin/env python
"""QwenTrans desktop app.

The window is one open spread, like a facing-page bilingual edition: what you
type sits on the left page, its translation on the right. A word or two opens
a dictionary entry instead, with the answer marked in highlighter.
"""

import html
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import PySide6
from PySide6.QtCore import QCoreApplication, QEvent, Qt, Signal, Slot
from PySide6.QtGui import (
    QFont,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QPainter,
    QShortcut,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

import translator_core as core

APP_NAME = "QwenTrans"
APP_ID = "com.qwentrans.app"
IS_MAC = sys.platform == "darwin"

# Reading sizes in px. Short text is set large, the way a headword is.
SIZE_HEADWORD = 28
SIZE_PHRASE = 20
SIZE_PASSAGE = 16

PLACEHOLDER = "Type a word or a passage"
PAGE_MARGIN = 26
GUTTER = 9

# The annotation voice of a printed dictionary: an italic serif for Latin
# text, and Kaiti, its conventional counterpart, for Chinese examples.
LATIN_ANNOTATION = "'Charter', 'Georgia', 'Cambria'"
CHINESE_ANNOTATION = "'Kaiti SC', 'STKaiti', 'KaiTi'"


@dataclass(frozen=True)
class Palette:
    desk: str  # the bar under the spread
    page: str
    answer: str
    rule: str  # gutter and hairlines
    ink: str
    faded: str  # secondary text
    marker: str  # highlighter behind the answer
    marker_ink: str
    pen: str  # anything you can press or that names a group
    pen_hover: str
    pen_ink: str
    hover: str  # quiet buttons under the pointer
    alert: str


DARK = Palette(
    desk="#11121A",
    page="#12131E",
    answer="#171823",
    rule="#34363C",
    ink="#E4E8F1",
    faded="#8D97AC",
    marker="#F4D650",
    marker_ink="#1B2233",
    pen="#7C9BFF",
    pen_hover="#93ADFF",
    pen_ink="#10162A",
    hover="#292B32",
    alert="#FF9B85",
)

LIGHT = Palette(
    desk="#E9ECF2",
    page="#FBFCFE",
    answer="#FBFCFE",
    rule="#D5DAE4",
    ink="#1B2540",
    faded="#6A748C",
    marker="#FFE14D",
    marker_ink="#1B2540",
    pen="#2F4FD0",
    pen_hover="#2743B4",
    pen_ink="#FFFFFF",
    hover="#DCE1EA",
    alert="#B4382A",
)


def current_palette() -> Palette:
    scheme = QGuiApplication.styleHints().colorScheme()
    return LIGHT if scheme == Qt.ColorScheme.Light else DARK


def stylesheet(p: Palette) -> str:
    # The splitter handle is wide enough to grab but shows a one-pixel rule.
    before, after = (GUTTER // 2) / GUTTER, (GUTTER // 2 + 1) / GUTTER
    gutter = (
        "qlineargradient(x1:0, y1:0, x2:1, y2:0, "
        f"stop:0 {p.page}, stop:{before:.4f} {p.page}, "
        f"stop:{before + 0.0001:.4f} {p.rule}, stop:{after:.4f} {p.rule}, "
        f"stop:{after + 0.0001:.4f} {p.answer}, stop:1 {p.answer})"
    )
    return f"""
    QMainWindow, #bar {{ background: {p.desk}; }}
    #bar {{ border-top: 1px solid {p.rule}; }}
    #page {{ background: {p.page}; }}
    #answerPage {{ background: {p.answer}; }}
    #language {{ color: {p.faded}; font-size: 12px; }}
    QSplitter::handle {{ background: {gutter}; }}

    QPlainTextEdit, QTextBrowser {{
        background: transparent;
        border: none;
        color: {p.ink};
        selection-background-color: {p.pen};
        selection-color: {p.pen_ink};
    }}
    #pronunciation {{ color: {p.faded}; font-size: 14px; }}

    #status {{ color: {p.faded}; font-size: 12px; }}
    #status[alert="true"] {{ color: {p.alert}; }}

    QPushButton {{
        font-size: 13px;
        color: {p.ink};
        background: transparent;
        border: 1px solid transparent;
        border-radius: 7px;
        padding: 5px 12px;
    }}
    QPushButton:hover {{ background: {p.hover}; }}
    QPushButton:focus {{ border-color: {p.pen}; }}
    QPushButton:disabled {{ color: {p.rule}; }}

    QPushButton#primary {{
        background: {p.pen};
        color: {p.pen_ink};
        font-weight: 600;
        padding: 6px 16px;
    }}
    QPushButton#primary:hover {{ background: {p.pen_hover}; }}
    QPushButton#primary:focus {{ border-color: {p.ink}; }}

    QPushButton[segment] {{
        color: {p.faded};
        border: 1px solid {p.rule};
        border-radius: 0;
        padding: 4px 12px;
    }}
    QPushButton[segment="first"] {{
        border-top-left-radius: 7px;
        border-bottom-left-radius: 7px;
    }}
    QPushButton[segment="last"] {{
        border-top-right-radius: 7px;
        border-bottom-right-radius: 7px;
    }}
    QPushButton[segment="middle"] {{ border-left: none; border-right: none; }}
    QPushButton[segment]:checked {{ background: {p.rule}; color: {p.ink}; }}
    """


def reading_size(text: str) -> int:
    """Pick a type size for the text's length, counting CJK as double width."""
    width = sum(2 if ord(char) > 0x2E7F else 1 for char in text)
    if "\n" not in text and width <= 24:
        return SIZE_HEADWORD
    if width <= 140:
        return SIZE_PHRASE
    return SIZE_PASSAGE


def entry_html(items: List[core.Item], plan: core.Plan, p: Palette, size: int) -> str:
    """Typeset a dictionary entry for the right-hand page.

    The headword's own pronunciation is left out: it belongs to the source
    page, under the headword.
    """
    parts: List[str] = []
    senses: List[str] = []
    shown: List[str] = []

    def flush_senses() -> None:
        if senses:
            parts.append(
                '<table cellspacing="0" cellpadding="0">' + "".join(senses) + "</table>"
            )
            senses.clear()

    def annotation(text: str) -> str:
        if core.detect_language(text) == core.CHINESE:
            return f"font-family: {CHINESE_ANNOTATION}; font-size: 17px;"
        return f"font-family: {LATIN_ANNOTATION}; font-style: italic; font-size: 16px;"

    for item in items:
        text, extra = html.escape(item.text), html.escape(item.extra)
        if item.kind == core.SENSE:
            senses.append(
                f'<tr><td style="padding: 3px 28px 3px 0; font-size: 16px; '
                f'font-weight: 600;">{text}</td>'
                f'<td style="padding: 3px 0; font-size: 14px; color: {p.faded};">'
                f"{extra}</td></tr>"
            )
            shown.append(item.kind)
            continue
        flush_senses()
        if item.kind == core.PHONETIC:
            if shown:
                # Another reading of the same headword.
                parts.append(
                    f'<p style="margin: 30px 0 0 0; font-size: 14px; color: {p.faded};">'
                    f"{html.escape(plan.text)}&nbsp;&nbsp;{text}</p>"
                )
            else:
                continue
        elif item.kind == core.TRANSLATION:
            top = 8 if shown else 0
            parts.append(
                f'<p style="margin: {top}px 0 0 0; font-size: {size}px; font-weight: 600;">'
                f'<span style="background-color: {p.marker}; color: {p.marker_ink};">'
                f"&nbsp;{text}&nbsp;</span></p>"
            )
        elif item.kind == core.TRANSLATION_PHONETIC:
            parts.append(
                f'<p style="margin: 8px 0 0 0; font-size: 14px; color: {p.faded};">{text}</p>'
            )
        elif item.kind == core.POS:
            parts.append(
                f'<p style="margin: 22px 0 4px 0; font-family: {LATIN_ANNOTATION}; '
                f'font-style: italic; font-size: 16px; color: {p.pen};">{text}</p>'
            )
        elif item.kind == core.EXAMPLE:
            top = 12 if shown[-1:] == [core.EXAMPLE] else 28
            parts.append(
                f'<p style="margin: {top}px 0 0 0; {annotation(item.text)}">{text}</p>'
            )
            if extra:
                parts.append(
                    f'<p style="margin: 3px 0 0 0; font-size: 14px; color: {p.faded};">'
                    f"{extra}</p>"
                )
        else:
            parts.append(f'<p style="margin: 10px 0 0 0; font-size: 15px;">{text}</p>')
        shown.append(item.kind)
    flush_senses()
    return "".join(parts)


class ElidedLabel(QLabel):
    """A one-line label that trims its text with an ellipsis when cramped."""

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        text = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self.width())
        painter.drawText(self.rect(), Qt.AlignLeft | Qt.AlignVCenter, text)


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


def load_app_icon() -> QIcon:
    if getattr(sys, "frozen", False):
        if IS_MAC:
            # The app bundle carries its own icon. Setting one here would
            # replace the Dock tile with the bare, unpadded image.
            return QIcon()
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    else:
        base = Path(__file__).resolve().parent
    names = ["favicon.png", "favicon.ico"]
    if IS_MAC:
        names.insert(0, "build_assets/QwenTrans.icns")
    for name in names:
        if (base / name).exists():
            return QIcon(str(base / name))
    return QIcon()


class TranslatorWindow(QMainWindow):
    # Emitted from the worker thread; Qt queues them onto the UI thread.
    part_received = Signal(int, object)
    request_finished = Signal(int, str)

    def __init__(self) -> None:
        super().__init__()
        self._request = 0  # bumped per request; stale workers notice and stop
        self._busy = False
        self._started = 0.0
        self._plan: Optional[core.Plan] = None
        self._items: List[core.Item] = []
        self._translation = ""

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(load_app_icon())
        self.resize(1100, 700)
        self.setMinimumSize(720, 420)

        self.source_language = QLabel(objectName="language")
        self.target_language = QLabel(objectName="language")

        self.source_edit = QPlainTextEdit()
        self.source_edit.setPlaceholderText(PLACEHOLDER)
        self.output = QTextBrowser()
        self.output.setOpenLinks(False)
        for editor in (self.source_edit, self.output):
            editor.setFrameShape(QFrame.NoFrame)
            editor.setAttribute(Qt.WA_MacShowFocusRect, False)
            editor.document().setDocumentMargin(0)
            editor.setViewportMargins(PAGE_MARGIN, 10, PAGE_MARGIN, PAGE_MARGIN)

        # The headword's pronunciation, placed right under the typed text.
        self.pronunciation = QLabel(self.source_edit.viewport(), objectName="pronunciation")
        self.pronunciation.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.pronunciation.hide()
        self.source_edit.viewport().installEventFilter(self)
        self.source_edit.installEventFilter(self)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(GUTTER)
        splitter.addWidget(self._page(self.source_language, self.source_edit))
        splitter.addWidget(self._page(self.target_language, self.output, name="answerPage"))
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([10_000, 10_000])

        self.modes = QButtonGroup(self)
        mode_row = QHBoxLayout()
        mode_row.setSpacing(0)
        for position, (label, mode, tip) in zip(
            ("first", "middle", "last"),
            (
                ("Auto", core.AUTO, "Decide from the length of the text"),
                ("Word", core.DICT, "Always open a dictionary entry"),
                ("Text", core.MT, "Always translate as a passage"),
            ),
        ):
            button = QPushButton(label)
            button.setCheckable(True)
            button.setProperty("segment", position)
            button.setProperty("mode", mode)
            button.setToolTip(tip)
            button.setCursor(Qt.PointingHandCursor)
            self.modes.addButton(button)
            mode_row.addWidget(button)
        self.modes.buttons()[0].setChecked(True)
        self.modes.buttonToggled.connect(self.refresh_direction)

        self.status = ElidedLabel()
        self.status.setObjectName("status")

        keys = "⌘" if IS_MAC else "Ctrl+"
        self.clear_button = QPushButton("Clear")
        self.clear_button.setToolTip("Clear both pages (Esc)")
        self.clear_button.clicked.connect(self.clear_or_cancel)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setToolTip(f"Copy the translation ({keys}{'⇧' if IS_MAC else 'Shift+'}C)")
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy_translation)
        self.run_button = QPushButton(objectName="primary")
        self.run_button.setCursor(Qt.PointingHandCursor)
        self.run_button.clicked.connect(self.run)
        self._run_labels = {
            core.DICT: f"Look up  {keys}↵",
            core.MT: f"Translate  {keys}↵",
        }

        bar = QWidget(objectName="bar")
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(PAGE_MARGIN - 10, 10, PAGE_MARGIN - 10, 10)
        bar_layout.setSpacing(8)
        bar_layout.addLayout(mode_row)
        bar_layout.addSpacing(8)
        bar_layout.addWidget(self.status, 1)
        bar_layout.addWidget(self.clear_button)
        bar_layout.addWidget(self.copy_button)
        bar_layout.addWidget(self.run_button)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(splitter, 1)
        layout.addWidget(bar)
        self.setCentralWidget(central)

        # In Qt shortcut strings on macOS, "Ctrl" is the Command key.
        for sequence in ("Ctrl+Return", "Ctrl+Enter"):
            QShortcut(QKeySequence(sequence), self).activated.connect(self.run)
        QShortcut(QKeySequence(Qt.Key_Escape), self).activated.connect(
            self.clear_or_cancel
        )
        QShortcut(QKeySequence("Ctrl+Shift+C"), self).activated.connect(
            self.copy_translation
        )
        if IS_MAC:
            delete_line = QShortcut(QKeySequence("Ctrl+Backspace"), self.source_edit)
            delete_line.setContext(Qt.WidgetShortcut)
            delete_line.activated.connect(self.delete_input_to_line_start)

        self.part_received.connect(self.handle_part)
        self.request_finished.connect(self.handle_finished)
        self.source_edit.textChanged.connect(self.handle_source_edited)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.apply_theme)

        self.apply_theme()
        # Size the main button for its longer label so the bar never shifts.
        self.run_button.setText(max(self._run_labels.values(), key=len))
        self.run_button.setMinimumWidth(self.run_button.sizeHint().width())
        self.handle_source_edited()
        self.source_edit.setFocus()

    @staticmethod
    def _page(language: QLabel, editor: QWidget, *, name: str = "page") -> QWidget:
        page = QWidget(objectName=name)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(0)
        language.setContentsMargins(PAGE_MARGIN, 0, PAGE_MARGIN, 0)
        layout.addWidget(language)
        layout.addWidget(editor, 1)
        return page

    # --- Appearance ----------------------------------------------------------

    @Slot()
    def apply_theme(self) -> None:
        self.theme = current_palette()
        self.setStyleSheet(stylesheet(self.theme))
        self.render_output()

    def set_status(self, message: str, alert: bool = False) -> None:
        self.status.setText(message)
        self.status.setToolTip(message if alert else "")
        if self.status.property("alert") != alert:
            self.status.setProperty("alert", alert)
            self.status.style().unpolish(self.status)
            self.status.style().polish(self.status)
        self.status.update()

    def current_plan(self) -> core.Plan:
        mode = self.modes.checkedButton().property("mode")
        return core.make_plan(self.source_edit.toPlainText(), mode=mode)

    @Slot()
    def handle_source_edited(self) -> None:
        self.pronunciation.hide()
        text = self.source_edit.toPlainText()
        size = reading_size(text.strip())
        font = self.source_edit.font()
        if font.pixelSize() != size:
            font.setPixelSize(size)
            self.source_edit.setFont(font)
            # The placeholder is painted with the viewport's font, which a
            # style sheet stops from following the editor's.
            self.source_edit.viewport().setFont(font)
        self.refresh_direction()

    @Slot()
    def refresh_direction(self) -> None:
        """Keep the page headings and the main button in step with the input."""
        plan = self.current_plan()
        if plan.text:
            self.source_language.setText(core.display_name(plan.source))
            self.target_language.setText(core.display_name(plan.target))
        else:
            self.source_language.setText("中文 or English")
            self.target_language.setText("")
        self.run_button.setText(self._run_labels[plan.mode])

    def place_pronunciation(self) -> None:
        cursor = QTextCursor(self.source_edit.document())
        cursor.movePosition(QTextCursor.End)
        last_line = self.source_edit.cursorRect(cursor)
        self.pronunciation.adjustSize()
        self.pronunciation.move(0, last_line.bottom() + 8)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() == QEvent.InputMethod:
            # Text still being composed in an input method is not in the
            # document yet, so Qt would keep painting the placeholder under it.
            composing = bool(event.preeditString())
            self.source_edit.setPlaceholderText("" if composing else PLACEHOLDER)
        elif event.type() == QEvent.Resize and self.pronunciation.isVisible():
            self.place_pronunciation()
        return super().eventFilter(watched, event)

    def render_output(self) -> None:
        plan = self._plan
        if plan is None:
            return
        size = reading_size(plan.text)
        if plan.mode == core.DICT:
            self.output.setHtml(entry_html(self._items, plan, self.theme, size))
        else:
            font = self.output.font()
            font.setPixelSize(size)
            self.output.setFont(font)
            self.output.setPlainText(self._translation)

    # --- Requests ------------------------------------------------------------

    @Slot()
    def run(self) -> None:
        plan = self.current_plan()
        if not plan.text:
            return
        self._request += 1
        self._busy = True
        self._started = time.monotonic()
        self._plan = plan
        self._items = []
        self._translation = ""
        self.output.clear()
        self.pronunciation.hide()
        self.copy_button.setEnabled(False)
        self.clear_button.setText("Stop")
        self.set_status("Looking up…" if plan.mode == core.DICT else "Translating…")
        threading.Thread(
            target=self._work, args=(self._request, plan), daemon=True
        ).start()

    def _work(self, request: int, plan: core.Plan) -> None:
        """Runs on a worker thread. Stops quietly once its request is stale."""
        try:
            stream = core.lookup(plan) if plan.mode == core.DICT else core.translate(plan)
            for part in stream:
                if request != self._request:
                    return
                self.part_received.emit(request, part)
            self.request_finished.emit(request, "")
        except Exception as exc:
            self.request_finished.emit(request, core.describe_error(exc))

    @Slot(int, object)
    def handle_part(self, request: int, part: object) -> None:
        if request != self._request or not self._busy:
            return
        if isinstance(part, core.Item):
            if part.kind == core.PHONETIC and not self._items:
                self.pronunciation.setText(part.text)
                self.place_pronunciation()
                self.pronunciation.show()
            self._items.append(part)
        else:
            self._translation = str(part)
        self.render_output()
        self.copy_button.setEnabled(bool(self.text_to_copy()))

    @Slot(int, str)
    def handle_finished(self, request: int, error: str) -> None:
        if request != self._request or not self._busy:
            return
        self._busy = False
        self.clear_button.setText("Clear")
        looking_up = self._plan is not None and self._plan.mode == core.DICT
        if error:
            action = "Lookup" if looking_up else "Translation"
            self.set_status(f"{action} failed. {error}", alert=True)
        elif not (self._items or self._translation.strip()):
            self.set_status("Nothing came back. Try again.", alert=True)
        else:
            seconds = time.monotonic() - self._started
            action = "Looked up" if looking_up else "Translated"
            self.set_status(f"{action} in {seconds:.1f} s")

    def text_to_copy(self) -> str:
        """The answer itself: the best translation, not the whole entry."""
        if self._plan is None or self._plan.mode == core.MT:
            return self._translation
        preferred = (core.TRANSLATION, core.SENSE)
        for kind in preferred:
            for item in self._items:
                if item.kind == kind:
                    return item.text
        return ""

    @Slot()
    def copy_translation(self) -> None:
        text = self.text_to_copy()
        if text:
            QApplication.clipboard().setText(text)
            self.set_status("Copied")

    @Slot()
    def clear_or_cancel(self) -> None:
        if self._busy:
            self._request += 1  # the running worker sees this and stops
            self._busy = False
            self.clear_button.setText("Clear")
            self.set_status("Stopped")
            return
        self._plan = None
        self._items = []
        self._translation = ""
        self.source_edit.clear()
        self.output.clear()
        self.copy_button.setEnabled(False)
        self.set_status("")
        self.source_edit.setFocus()

    @Slot()
    def delete_input_to_line_start(self) -> None:
        cursor = self.source_edit.textCursor()
        if not cursor.hasSelection():
            cursor.movePosition(QTextCursor.StartOfLine, QTextCursor.KeepAnchor)
        cursor.removeSelectedText()
        self.source_edit.setTextCursor(cursor)


def main() -> int:
    configure_windows_app_id()
    configure_qt_plugins()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app_icon = load_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)
    font = QFont(app.font())
    font.setPixelSize(13)
    app.setFont(font)
    window = TranslatorWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
