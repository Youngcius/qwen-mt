#!/usr/bin/env python
"""
Suggestions:
- If you want to translate a text with high quality, you should use qwen-mt-plus model.
- If you want to translate a text with fast speed or low cost, you should use qwen-mt-turbo model.

Model Parameters and Costs:
+---------------+--------------+------------+------------+----------------------+----------------------+
|   Model Name  |Context Length| Max Input  | Max Output | Input Cost(per 1k)   | Output Cost(per 1k)  |
+---------------+--------------+------------+------------+----------------------+----------------------+
| qwen-mt-plus  | 4,096        | 2,048      | 2,048      | 0.0018               | 0.0054               |
| qwen-mt-turbo | N/A          | N/A        | N/A        | 0.0007               | 0.00195              |
+---------------+--------------+------------+------------+----------------------+----------------------+
"""

import os
import re
import typer
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich import print as rich_print
from openai import OpenAI
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.formatted_text import HTML


app = typer.Typer()
console = Console()

# Initialize the OpenAI client
client = OpenAI(
    api_key=os.getenv('DASHSCOPE_API_KEY', 'sk-9de873df40534a9fb42e60efb2a7e02b'),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)

def detect_language(text: str) -> str:
    """
    Simple language detection based on character sets.
    Returns 'Chinese' if Chinese characters are detected, 'English' otherwise.
    """
    # Check if text contains Chinese characters
    chinese_pattern = re.compile(r'[\u4e00-\u9fff]+')
    if chinese_pattern.search(text):
        return "Chinese"
    else:
        return "English"

def translate_text(
    text: str, 
    source_lang: str = "auto", 
    target_lang: str = "English"
) -> str:
    """Translate text using Qwen-MT model"""
    try:
        messages = [
            {
                "role": "user",
                "content": text
            }
        ]

        translation_options = {
            "source_lang": source_lang,
            "target_lang": target_lang
        }

        completion = client.chat.completions.create(
            model="qwen-mt-plus",
            messages=messages,
            extra_body={
                "translation_options": translation_options
            }
        )

        return completion.choices[0].message.content
    except Exception as e:
        console.print(f"[red]Error during translation: {str(e)}[/red]")
        return ""

@app.command()
def translate(
    text: str,
    source: str = typer.Option("auto", help="Source language (auto for auto-detection)"),
    target: str = typer.Option("auto", help="Target language for translation")
):
    """
    Translate text using Qwen-MT model with automatic language detection.
    If target language is not specified, Chinese text will be translated to English,
    and English text will be translated to Chinese.
    
    Example usage:
    python translator.py translate "你好，世界"
    python translator.py translate "Hello, world"
    python translator.py translate "Bonjour" --target "Chinese"
    """
    console.print(Panel(f"[bold blue]Qwen-MT Translator[/bold blue]", expand=False))
    
    # Auto-detect source language if not specified
    if source == "auto":
        source = detect_language(text)
    
    # Auto-determine target language if not specified
    if target == "auto":
        target = "English" if source == "Chinese" else "Chinese"
    
    # Show source text
    console.print("[bold green]Source Text:[/bold green]")
    console.print(Panel(text, title=f"[italic]{source}[/italic]", border_style="green"))
    
    # Perform translation
    with console.status("[bold yellow]Translating...", spinner="clock"):
        translated_text = translate_text(text, source, target)
    
    if translated_text:
        # Show translated text
        console.print("[bold blue]Translated Text:[/bold blue]")
        console.print(Panel(translated_text, title=f"[italic]{target}[/italic]", border_style="blue"))
    else:
        console.print("[red]Translation failed.[/red]")

@app.command()
def interactive():
    """
    Start interactive translation mode with automatic language detection.
    Type 'quit' or 'exit' to stop. Ctrl+D also exits.
    Ctrl+C cancels the current input line.
    """
    console.print(Panel(
        "[bold blue]Qwen-MT Interactive Translator[/bold blue]\n"
        "Auto-detects language: Chinese <-> English\n"
        "[dim]quit/exit to stop | Ctrl+D to exit | Ctrl+C to cancel input | Up/Down for history[/dim]",
        expand=False,
    ))

    history_path = os.path.expanduser("~/.qwen_mt_history")
    session: PromptSession[str] = PromptSession(
        history=FileHistory(history_path),
    )

    while True:
        try:
            text = session.prompt(HTML("<ansigreen><b>Translate&gt; </b></ansigreen>"))
        except KeyboardInterrupt:
            # Ctrl+C: cancel current input, continue loop
            continue
        except EOFError:
            # Ctrl+D: exit
            console.print("[bold blue]Goodbye![/bold blue]")
            break

        if text.lower() in ['quit', 'exit']:
            console.print("[bold blue]Goodbye![/bold blue]")
            break

        if not text.strip():
            continue

        # Auto-detect source language
        source = detect_language(text)

        # Determine target language
        target = "English" if source == "Chinese" else "Chinese"

        console.print(f"[dim]{source} → {target}[/dim]")

        # Perform translation
        with console.status("[bold yellow]Translating...", spinner="clock"):
            translated_text = translate_text(text, source, target)

        if translated_text:
            console.print(Panel(translated_text, title=f"[italic]{target}[/italic]", border_style="blue"))
        else:
            console.print("[red]Translation failed.[/red]")

@app.callback(invoke_without_command=True)
def callback(ctx: typer.Context):
    """
    Qwen-MT Translator CLI - A simple translation tool using Alibaba's Qwen-MT model.
    Runs interactive mode by default if no subcommand is given.
    """
    if ctx.invoked_subcommand is None:
        interactive()

if __name__ == "__main__":
    app()
