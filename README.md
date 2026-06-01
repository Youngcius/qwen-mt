# Qwen-MT translator

This is a translator implemented with the Qwen-MT API.

The desktop app is published as **QwenTrans**.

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

## GUI

Run the cross-platform desktop app:

```bash
python translator_gui.py
```

The GUI auto-detects Chinese text and translates it to English. Other text is
translated to Chinese.

Shortcuts:

- Translate: Ctrl+Enter on Windows/Linux, Cmd+Enter on macOS
- Clear: Esc

## CLI

Run one translation:

```bash
python translator.py translate "Hello, world"
```

Run interactive mode:

```bash
python translator.py
```

## Release Builds

Build the Windows app directory and installer:

```powershell
.\scripts\build_windows.ps1 -Version 0.1.0
```

The Windows build creates `dist\QwenTrans`. If Inno Setup is installed and
`iscc` is on `PATH`, it also creates:

```text
release\QwenTrans-Setup-0.1.0-Windows.exe
```

Build the macOS app and DMG on macOS:

```bash
./scripts/build_macos.sh 0.1.0
```

The macOS build creates:

```text
dist/QwenTrans.app
release/QwenTrans-0.1.0-macOS.dmg
```
