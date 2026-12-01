# Local Desktop Automation Bot

## Objective

Create an open-source, local-only desktop automation application that can:

- automate project and file operations in Visual Studio Code;
- simulate paced keyboard typing;
- automate live Microsoft Excel workbooks;
- edit local spreadsheet workbooks without requiring Microsoft Excel;
- generate workbooks and charts headlessly;
- perform optional local web research;
- pause, stop, resume, and checkpoint work.

This is a clean-room implementation. It must not use or copy code, assets, configuration, licensing identifiers, or proprietary files from the existing installed executable.

## Explicit exclusions

- no license keys or license-server checks;
- no proprietary source, assets, configuration, or identifiers copied from the existing executable;
- no bundled Firebase credentials or secrets;
- no usage or crash telemetry outside explicitly user-controlled remote settings;
- no automatic update checks or hidden network services;
- no collection or transmission of source, workbook, or user data unless the user explicitly enables remote Firebase integration;

## Firebase remote control

Firebase Realtime Database support is optional. It will use environment variables or a user-owned local `.env` file:

- `FIREBASE_DB_URL`;
- `FIREBASE_AUTH_TOKEN` for a database access token, if required;
- `FIREBASE_CLIENT_ID` for an optional sender/instance identifier;
- `REMOTE_PAIR_PASSPHRASE` for locally generated pairing validation.

The remote module will poll only the configured database, accept an explicit allowlist of commands, and never execute arbitrary shell commands. Commands will be limited to status, pause, resume, stop, start, and pair/unpair. Every command has a maximum age and an instance identifier. Credentials remain outside source control.

## Target platform

- primary target: Windows;
- secondary target: cross-platform GUI behavior;
- Windows-only features must be isolated behind adapters and report clear unsupported states on other platforms.

## Proposed stack

- Python 3.12;
- PySide6 for the desktop interface;
- pynput for simulated local keyboard input;
- Playwright for explicitly initiated local web research;
- Microsoft Excel COM automation through `pywin32` and `xlwings` on Windows;
- `openpyxl` for headless workbook generation;
- JSON files for local preferences and checkpoints;
- pytest for unit and integration tests.

## MVP modules

```text
src/
  app.py
  config.py
  paths.py
  automation/
    vscode.py
    keyboard.py
    focus_guard.py
  excel/
    models.py
    live_controller.py
    workbook_builder.py
  research/
    web_research.py
  session/
    runner.py
    checkpoint.py
  ui/
    main_window.py
    pages.py
    worker.py
tests/
```

## MVP workflows

### 1. VS Code automation

- locate an existing or newly created workspace;
- open a workspace or file;
- create folders and files through the VS Code interface or local file APIs;
- verify focus before keyboard input;
- stop typing if the user deliberately interferes or the target window loses focus;
- restore normal keyboard operation after stop or pause.

### 2. Human-paced typing

- load local source text or project files;
- normalize supported source text;
- pace character input with configurable minimum and maximum delays;
- optionally add realistic but bounded typo and correction behavior;
- support countdown, pause, resume, stop, and ETA reporting;
- provide a dry-run mode that prints or previews actions without sending keys.

### 3. Live Excel automation

- detect and connect to a locally running Excel instance or create a local workbook;
- write values and formulas;
- apply basic formats;
- create tables and charts;
- save and close workbooks cleanly;
- use COM retry and bounded focus checks.
- not act silently if Excel is unavailable or the active workbook is ambiguous.

### 4. Headless workbook generation

- generate workbooks from local manifest JSON;
- write cells, formulas, styles, tables, and supported chart types;
- avoid requiring Excel or COM;
- save to a user-selected local path.
- provide a built-in grid editor for creating and editing `.xlsx` files.
- use live Excel COM only as an optional integration when Microsoft Excel is installed.

### 5. Local web research

- require an explicit user action;
- use Playwright Chromium locally;
- support blocked/stop-aware searches;
- store results only in local session output;
- no automatic remote submission or background upload.

### 6. Session control

- persist local preferences and checkpoints;
- support pause, stop, resume, and discard;
- atomically write checkpoints;
- expose progress and errors in the UI;
- keep all state under the user config directory or project-local output folder.

## UI

The first implementation will use a PySide6 main window with:

- workspace/source selection;
- VS Code automation controls;
- Excel live/headless mode controls;
- web-research controls;
- progress and status;
- pause, resume, and stop controls;
- settings for delays and typing behavior;
- explicit local-only status indicator.

## Security and privacy

- use no external API keys or cloud credentials;
- make network access opt-in and visible;
- validate file paths before project import or workbook output;
- never execute copied or imported source before an explicit local build/run action;
- isolate optional shell commands behind allowlists;
- do not scan unrelated directories.
- add a clear README explaining permissions and automation behavior.

## Acceptance criteria

- a user can start the application locally without a license;
- no network request is made by default;
- a user can import a local folder or ZIP and preview the files;
- dry-run typing sends no keyboard events;
- a stop command interrupts active typing within a short bounded interval;
- a pause/resume cycle preserves session state;
- live Excel mode works only with local Excel COM;
- headless workbook mode works without Excel installed;
- no Firebase, pairing, telemetry, update, or licensing module is present;
- unit tests cover pacing, file classification, checkpointing, manifest validation, and workbook generation;
- Windows automation smoke tests cover VS Code focus and Excel availability.

## Open-source project requirements

- add MIT or Apache-2.0 license text only after the user chooses;
- add README, dependency manifest, and run instructions;
- avoid proprietary assets;
- preserve third-party package license notices;
- add `.gitignore`, local config defaults, and test configuration.

## Recommended implementation phases

1. scaffold PySide6 shell and local configuration;
2. add source-folder import and dry-run typing;
3. add VS Code focus/file automation and pacing;
4. add pause/stop/resume and checkpoint persistence;
5. add headless workbook generation;
6. add live Excel automation;
7. add optional Playwright local research;
8. add tests, packaging, and documentation.
