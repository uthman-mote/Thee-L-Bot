# Thee-L-Bot

An open-source, clean-room desktop automation tool for Visual Studio Code and Microsoft Excel.

## Features

- local VS Code workspace and file automation;
- multi-file project builds into a separate output folder, preserving the source;
- build-queue preview and safe resume of matching partial outputs;
- bounded human-paced typing with VS Code foreground-focus checks;
- configurable typing pace and startup countdown;
- a dark dashboard with workspace, build queue, settings, and live monitor views;
- a built-in spreadsheet editor that creates and edits `.xlsx` files without Microsoft Excel;
- optional live Microsoft Excel integration on Windows;
- headless workbook, formula, style, table, and chart generation;
- explicit Playwright research support;
- pause, resume, stop, dry-run, and local checkpoints;
- optional Firebase remote commands using your own credentials.

## No payment or device whitelist

The application is MIT-licensed and has no payment, account, activation, license-key, license-server, or device-allowlist requirement. All local features work without Firebase or any online service.

Firebase remote control is an optional integration that is disabled by default. Its optional pairing passphrase protects remote commands only; it does not restrict local use of the application.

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

No license checks, telemetry, or update polling are included. The project does not ship a pairing server or credentials.

## Optional Firebase remote control

Copy `.env.example` to `.env` and set your own Firebase database URL and auth token. Network activity remains disabled until `REMOTE_CONTROL_ENABLED=true`.

## Safety

Project builds copy supported source and project-configuration files into the selected output folder; they do not modify the source or overwrite different existing target files. A matching partial output can be resumed. Preview Build only scans the queue and does not write files or send keyboard events.

Single-file live typing gives a configurable switch-to-VS-Code countdown, checks the foreground process before each key, and aborts when focus leaves VS Code. Microsoft Excel is optional: spreadsheet creation and editing use the built-in local editor when Excel is unavailable. Firebase commands are restricted to status, pause, resume, stop, start, pair, and unpair.
