# Thee-L-Bot

An open-source, clean-room desktop automation tool for Visual Studio Code and Microsoft Excel.

## Features

- local VS Code workspace and file automation;
- bounded human-paced keyboard typing;
- live Excel automation on Windows;
- headless workbook, formula, style, table, and chart generation;
- explicit Playwright research support;
- pause, resume, stop, dry-run, and local checkpoints;
- optional Firebase remote commands using your own credentials.

## Run

```powershell
py -3.12 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -e ".[windows,test,build]"
python -m playwright install chromium
python -m src.app
```

## Build a Windows executable

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[windows,test,build]"
.\build.ps1
```

The single-file executable is written to `dist\Thee-L-Bot.exe`. Playwright's browser is not bundled; install Chromium separately if you use web research.

No licensing, telemetry, update polling, pairing server, or credentials are included.

## Optional Firebase remote control

Copy `.env.example` to `.env` and set your own Firebase database URL and auth token. Network activity remains disabled until `REMOTE_CONTROL_ENABLED=true`.

## Safety

Dry-run mode never sends keyboard events. Review the selected workspace and active window before using live keyboard automation. Firebase commands are restricted to status, pause, resume, stop, start, pair, and unpair.
