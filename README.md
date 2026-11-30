# Qwen-MT translator

A Chinese ⇄ English translator built on Alibaba's DashScope API, with a
terminal client and a desktop app published as **QwenTrans**.

One API key, two routes:

- **A word or short phrase** opens a dictionary entry: pronunciation, senses
  grouped by part of speech, and example sentences. It is written by
  `qwen3.8-flash` with thinking switched off, so the first line arrives in
  under a second.
- **A sentence or passage** is translated by `qwen-mt-plus`.

Text counts as a word when it is one or two Latin-script words, or up to four
Chinese characters, with no punctuation or line breaks. Everything else is a
passage. The language is detected: Chinese is translated to English, anything
else to Chinese.

## Setup

```bash
python -m venv .venv
```

On Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Set `DASHSCOPE_API_KEY` to use your own key.

## CLI

```bash
python translator.py                     # interactive session
python translator.py 投射                 # dictionary entry
python translator.py "Hello, world"      # translation
```

Start the text with a directive to override the defaults, in one-off calls and
in the interactive session alike:

| Directive | Effect |
| --- | --- |
| `:en`, `:zh` | Translate into English or Chinese |
| `:d` | Open a dictionary entry, whatever the length |
| `:t` | Translate plainly, even a single word |

```bash
python translator.py :en 卷
python translator.py :d look forward to
```

When the output is piped, a translation prints as plain text with no frame:

```bash
python translator.py "Hello, world" | pbcopy
```

## GUI

```bash
python translator_gui.py
```

Type on the left page; the result appears on the right. The main button reads
"Look up" or "Translate" depending on which route the text will take, and the
Auto / Word / Text switch forces one. The window follows the system's light or
dark appearance.

Shortcuts (Cmd on macOS, Ctrl elsewhere):

- Look up or translate: Cmd+Enter
- Copy the translation: Cmd+Shift+C
- Stop a running request, or clear both pages: Esc

## Code layout

- `translator_core.py`: routing, prompts and the two streaming API calls,
  shared by both clients. The models are two constants at the top.
- `translator.py`: the terminal client.
- `translator_gui.py`: the desktop app.

## Release Builds

Build the Windows app directory and installer:

```powershell
.\scripts\build_windows.ps1 -Version 0.2.0
```

The Windows build creates `dist\QwenTrans`. If Inno Setup is installed and
`iscc` is on `PATH`, it also creates:

```text
release\QwenTrans-Setup-0.2.0-Windows.exe
```

Build the macOS app and DMG on macOS:

```bash
./scripts/build_macos.sh 0.2.0
```

The macOS build creates:

```text
dist/QwenTrans.app
release/QwenTrans-0.2.0-macOS.dmg
```

The macOS icon, `build_assets/QwenTrans.icns`, is generated from the favicon
with the margins and rounded tile that the Dock expects. After changing the
favicon, regenerate it:

```bash
python scripts/make_icon.py
```
