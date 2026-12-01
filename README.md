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
python -m pip install -e ".[windows,test]"
python -m playwright install chromium
python -m src.app
```

No licensing, telemetry, update polling, pairing server, or credentials are included.

## Optional Firebase remote control

Copy `.env.example` to `.env` and set your own Firebase database URL and auth token. Network activity remains disabled until `REMOTE_CONTROL_ENABLED=true`.

## Safety

Keyboard automation sends input only while the configured VS Code window is focused. Dry-run mode never sends keyboard events. Firebase commands are restricted to status, pause, resume, stop, start, pair, and unpair.
