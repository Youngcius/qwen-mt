<p align="center"><img src="web/icon-192.png" width="76" alt="QwenTrans open-book icon"></p>
<h1 align="center">QwenTrans</h1>
<p align="center"><strong>A Chinese–English dictionary and translator for desktop, terminal, and iPhone.</strong></p>
<p align="center">
  <a href="https://youngcius.github.io/qwen-mt/">Open web app</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#build-installers">Build installers</a> ·
  <a href="LICENSE">MIT License</a>
</p>
<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a></p>

![QwenTrans desktop dictionary showing pronunciation, English senses, and a bilingual example for 余晖](docs/images/desktop-dictionary.png)

Look up **余晖** to get *afterglow*, its pronunciation, and a bilingual example.
Paste a sentence or passage to get a translation. **Auto** picks the mode for
you, and **Word** and **Text** let you choose it yourself.

| Mode | What you get | Model |
| --- | --- | --- |
| **Word** | Pronunciation, meanings by part of speech, and example sentences | `qwen3.8-flash` |
| **Text** | A streaming Chinese ↔ English translation of a sentence or passage | `qwen-mt-plus` |

Auto treats one or two Latin-script words or up to four Chinese characters
as a dictionary lookup when there is no punctuation or line break. It detects
the input language and translates Chinese into English, or English into Chinese.

## Quick start

Create a virtual environment with `python -m venv .venv`. Activate it and
install the dependencies for your platform.

```bash
# macOS / Linux
source .venv/bin/activate
python -m pip install -r requirements.txt
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Set `DASHSCOPE_API_KEY` to your own [DashScope API key](https://www.alibabacloud.com/help/en/model-studio/get-api-key)
in the environment you use to launch the desktop or terminal client.

### Desktop

```bash
python translator_gui.py
```

Type on the left and read the result on the right. The app follows your
system's light or dark appearance. Press **Cmd/Control + Enter** to look up or
translate, **Cmd/Control + Shift + C** to copy, or **Esc** to stop or clear.

If you've installed the macOS bundle in Applications, run it from the shell
that has your API key configured:

```bash
/Applications/QwenTrans.app/Contents/MacOS/QwenTrans
```

### Terminal

```bash
python translator.py                               # Interactive session
python translator.py 余晖                           # Dictionary lookup
python translator.py "The lake was still at dusk."   # Sentence translation
python translator.py :en 卷                        # Force an English result
python translator.py :d look forward to            # Force dictionary mode
```

The directives `:en` and `:zh` choose the output language. Use `:d` for a
dictionary entry or `:t` for plain translation. Piping plain translation output
to another command skips the terminal frame, for example
`python translator.py "Hello, world" | pbcopy` on macOS.

### Web and iPhone

<p align="center"><img src="docs/images/mobile-translation.png" width="360" alt="QwenTrans in a mobile browser showing a Chinese sentence and its English translation"></p>

Open the [web app](https://youngcius.github.io/qwen-mt/) and provide your own
key when prompted. The browser stores the key locally and makes requests
directly to DashScope. On iPhone, open Safari and choose **Share → Add to Home
Screen** for the standalone view. Its browser storage is separate from Safari.

Press Return on a phone to translate or look up a word. On a desktop browser,
the usual shortcuts work. A bookmark or Shortcut can pass text with
`?q=<text>`. To run the web app locally, use
`python -m http.server -d web 8000` and visit `http://localhost:8000`.

## Build installers

```bash
./scripts/build_macos.sh 0.2.2
```

The macOS build creates `dist/QwenTrans.app` and
`release/QwenTrans-0.2.2-macOS.dmg`.

```powershell
.\scripts\build_windows.ps1 -Version 0.2.2
```

The Windows build creates `dist\QwenTrans`. With Inno Setup's `iscc` on
`PATH`, it also creates `release\QwenTrans-Setup-0.2.2-Windows.exe`.

## Project layout

- `translator_core.py` contains routing, prompts, and streaming requests shared by the Python clients.
- `translator.py` and `translator_gui.py` provide the terminal and desktop clients.
- `web/` contains the static web app. GitHub Pages deploys it when those files change on `master`.

Run `python scripts/make_icon.py` with Pillow installed to regenerate the
macOS and home-screen icons from the project artwork. The screenshots above
show the actual interfaces with sample responses.

## License

QwenTrans is released under the [MIT License](LICENSE).
