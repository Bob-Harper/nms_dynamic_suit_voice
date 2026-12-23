# Installation

## Requirements

- Windows 11 (tested environment)
- Python 3.11 available through the Windows Python Launcher (`py`)
- Git installed and available on `PATH` (used to provision `wav2wem` and support Git-based updates)
- An internet connection for dependency installation, TTS warmup, and converter setup

## Install

1. Extract the project archive to a folder you can write to.
2. Open PowerShell or Command Prompt in that folder.
3. Run:

   ```powershell
   py -3.11 installer.py
   ```

4. Select your interface language, choose automatic or guided step-by-step mode, and follow the prompts.

The installer sets up the project's `venv`, installs Python dependencies,
validates configuration files, copies mod files into the No Man's Sky `MODS`
directory, runs TTS warmup, provisions `wav2wem`, and creates a desktop
shortcut. The project does not require `.cmd` or batch launcher files.

## Launch

Use the desktop shortcut created by the installer (or run `launch_nms_dsv.py`)
to open the Qt control deck. Select **ENGAGE AI CORE** to start the watcher.
Closing the window minimizes it to the system tray; use **Show Control Deck**
to reopen it, or **CLOSE EVERYTHING** to stop all related processes and exit.

## Update

For ZIP updates, back up your configuration files (`config/user_customization.json`
and `config/environment_config.json`), extract the new archive over the
installation, and run `py -3.11 installer.py` from the project folder again.
For Git-based updates, use the **Updates** tab after converting the
installation to a tracked repository.
