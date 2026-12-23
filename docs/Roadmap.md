# NMS Dynamic Suit Voice — Master Roadmap & Architecture Goals

## Non-Destructive Configuration & System Transparency
- **Safe Config Migrations:** Ensure and insist on out-of-project backup locations to ensure user configs survive updates..
- **Config Inspector Page:** A read-only transparency view displaying the exact merged configuration state currently active in memory, selectable user vs system view.
- **System & Path Settings UI:** Expose core directory paths, runtime intervals, and all system config settings directly in the interface behind the "do not unless you know what you are doing".

## Unified Model Management & One-Stop Launcher
- **Self-Updater (ComfyUI-Style):** Built-in `git pull` integration already there. Expand with a requirements/package manager to update dependencies from the UI either individually or by rerunning requirements.txt.
- **Direct Game Launcher:**
  - Configure the path to `NMS.exe` and optional CLI startup arguments for power users.
  - One-click launch trigger directly inside the DSV Manager to turn the app into a complete, all-in-one launchpad.
  - No there are no plans to have this handle other people's mods.  this one is more than enough for me, if you want a mod manager - i would suggest the one provide by the wonderful folks at nexusmods.com

