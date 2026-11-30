#!/usr/bin/env python
"""QwenTrans on the command line.

    translator                      interactive session
    translator 投射                  a word opens its dictionary entry
    translator "Hello, world"       a sentence is translated
    translator :en 卷                :en / :zh set the target language
    translator :d look forward to   :d / :t force a dictionary entry or a plain translation
"""

import os
import sys
from typing import List

import typer
from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory
from rich.console import Console
from rich.live import Live
from rich.markup import escape
from rich.padding import Padding
from rich.panel import Panel
from rich.text import Text

import translator_core as core

app = typer.Typer(
    add_completion=False,
    help="Chinese ⇄ English translator. A word opens its dictionary entry, a "
    "sentence is translated. Run without arguments for an interactive session, "
    "or pass the text directly: translator 投射",
)
console = Console()

HISTORY_PATH = os.path.expanduser("~/.qwen_mt_history")
INDENT = 4

HEADWORD = "bold"
PRONUNCIATION = "dim"
ANSWER = "bold yellow"
PART_OF_SPEECH = "italic blue"
TERM = "bold"
FRAME = "blue"


def direction(plan: core.Plan) -> str:
    return f"{core.display_name(plan.source)} → {core.display_name(plan.target)}"


class EntryPrinter:
    """Prints a dictionary entry line by line, in translate-shell's layout.

    Each item only ever appends lines, so the entry can be printed while the
    model is still writing it.
    """

    def __init__(self, plan: core.Plan) -> None:
        self.plan = plan
        self.previous = ""
        self.in_definitions = False
        self._line(plan.text, HEADWORD)

    def _line(self, text: str = "", style: str = "", level: int = 0) -> None:
        # Padding keeps the indent on wrapped lines, but renders nothing at all
        # for empty text, so blank lines are printed directly.
        if not text:
            console.print()
            return
        console.print(
            Padding(Text(text, style=style), (0, 0, 0, level * INDENT), expand=False)
        )

    def _open_definitions(self) -> None:
        if self.in_definitions:
            return
        self.in_definitions = True
        self._line()
        console.print(Text.assemble("Definitions of ", (self.plan.text, "underline")))
        self._line(f"[ {direction(self.plan)} ]", PRONUNCIATION)

    def feed(self, item: core.Item) -> None:
        kind = item.kind
        if kind == core.PHONETIC:
            if self.previous:
                # A second reading of the same headword starts a new block.
                self._line()
                self._line(self.plan.text, HEADWORD)
                self.in_definitions = False
            self._line(f"({item.text})", PRONUNCIATION)
        elif kind == core.TRANSLATION:
            self._line()
            self._line(item.text, ANSWER)
        elif kind == core.TRANSLATION_PHONETIC:
            self._line(f"({item.text})", PRONUNCIATION)
        elif kind == core.POS:
            self._open_definitions()
            self._line()
            self._line(item.text, PART_OF_SPEECH)
        elif kind == core.SENSE:
            self._open_definitions()
            self._line(item.text, TERM, level=1)
            if item.extra:
                self._line(item.extra, level=2)
        elif kind == core.EXAMPLE:
            if self.previous != core.EXAMPLE:
                self._line()
                self._line("Examples")
            self._line(item.text, level=1)
            if item.extra:
                self._line(item.extra, PRONUNCIATION, level=2)
        else:
            self._line(item.text)
        self.previous = kind


def show_entry(plan: core.Plan) -> None:
    printer = EntryPrinter(plan)
    items = core.lookup(plan)
    with console.status("Looking up…", spinner="dots"):
        first = next(items, None)
    if first is None:
        raise RuntimeError("The dictionary returned an empty entry.")
    printer.feed(first)
    for item in items:
        printer.feed(item)
    console.print()


def translation_panel(plan: core.Plan, text: str) -> Panel:
    return Panel(
        Text(text),
        title=Text(direction(plan), style="italic"),
        title_align="left",
        border_style=FRAME,
    )


def show_translation(plan: core.Plan) -> None:
    stream = core.translate(plan)
    with console.status("Translating…", spinner="dots"):
        text = next(stream, "")
    if not text.strip():
        raise RuntimeError("The translation came back empty.")
    if not console.is_terminal:
        # Piped output: just the translation, no frame.
        for text in stream:
            pass
        print(text)
        return
    with Live(
        translation_panel(plan, text), console=console, refresh_per_second=12
    ) as live:
        for text in stream:
            live.update(translation_panel(plan, text))


def show(plan: core.Plan) -> bool:
    """Run one request and print the result. False when it failed."""
    if not plan.text:
        return True
    try:
        if plan.mode == core.DICT:
            show_entry(plan)
        else:
            show_translation(plan)
    except KeyboardInterrupt:
        console.print("Cancelled", style="dim")
        return False
    except Exception as exc:
        action = "Lookup" if plan.mode == core.DICT else "Translation"
        console.print(f"[red]{action} failed:[/red] {escape(core.describe_error(exc))}")
        return False
    return True


@app.command()
def translate(
    text: List[str] = typer.Argument(..., help="A word, a phrase or a passage."),
    source: str = typer.Option("auto", help="Source language; detected by default."),
    target: str = typer.Option(
        "auto", help="Target language; the other of Chinese and English by default."
    ),
):
    """
    Translate once and exit.

    A word or two-word phrase opens a dictionary entry; anything longer is
    translated as a passage. Start the text with :en or :zh to pick the target
    language, with :d or :t to force a dictionary entry or a plain translation.
    """
    plan = core.make_plan(" ".join(text), source=source, target=target)
    if not show(plan):
        raise typer.Exit(code=1)


@app.command()
def interactive():
    """
    Translate line by line. Ctrl+D or "exit" quits; Ctrl+C cancels the line.
    """
    console.print(
        Panel(
            "中文 ⇄ English, detected from what you type\n"
            "A word opens its dictionary entry, a sentence gets translated\n"
            "[dim]:en :zh set the target   :d :t force dictionary or translation\n"
            "Ctrl+D or exit to quit   Up and Down for history[/dim]",
            title=Text("QwenTrans", style="bold"),
            title_align="left",
            border_style=FRAME,
            expand=False,
        )
    )
    session: PromptSession[str] = PromptSession(history=FileHistory(HISTORY_PATH))
    while True:
        try:
            text = session.prompt(HTML("<ansigreen><b>›</b></ansigreen> ")).strip()
        except KeyboardInterrupt:
            continue
        except EOFError:
            break
        if text.lower() in ("quit", "exit"):
            break
        show(core.make_plan(text))


def main() -> None:
    args = sys.argv[1:]
    if not args:
        args = ["interactive"]
    elif args[0] not in ("translate", "interactive") and not args[0].startswith("-"):
        # `translator 投射` is short for `translator translate 投射`.
        args = ["translate", *args]
    app(args=args)


if __name__ == "__main__":
    main()
