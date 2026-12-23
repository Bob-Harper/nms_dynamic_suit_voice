# Dynamic No Man’s Sky Suit AI Voice Mod

Version: 2.0.0 (Procedural)<br>
Author: [Bob-Harper](https://github.com/Bob-Harper)<br>
Repository: [nms_dynamic_suit_voice](https://github.com/Bob-Harper/nms_dynamic_suit_voice)<br>
[Kilvoctu](https://github.com/Kilvoctu): Thank you for your excellent codebase contributions; especially for the code that monitors sound file access. Without your insights this might have been a short lived project since my original method stopped working after a game patch.<br><br>

## Contents
- [Overview](#overview)
  - [Core Mandates](#non-negotiable-core-mandates)
- [How the Tech Works](#how-the-tech-works)
- [Key Features](#key-features)
  - [Persistent User Configuration](#persistent-user-configuration-matrix)
- [Examples of Dynamic Output Variations](#examples-of-dynamic-output-variations)
- [Current Verified Limitations](#current-verified-limitations)
- [Installation & Deployment](#installation--deployment)
  - [Install](#install)
  - [Launching the DSV Control Deck](#launching-the-dsv-control-deck)
  - [Enhanced Debug Support](#enhanced-debug-support)
  - [Standalone Update Tab and Git Operations](#standalone-update-tab-and-git-operations)
- [Legacy LLM Users](#legacy-llm-users)
- [Future Framework Roadmap Ideas](#future-framework-roadmap-ideas)
- [Licensing & Third-Party Attributions](#licensing--third-party-open-source-attributions)
- [Special Acknowledgments](#special-acknowledgments)

## Overview

True to the spirit of No Man’s Sky, **DSV 2.0 is now 100% procedural.**

This mod replaces static exosuit AI voice lines in No Man’s Sky with dynamically assembled, non-repetitive lines powered by a curated procedural generation engine, local Kokoro ONNX TTS, and pure-Python audio DSP filters.

The local LLM has been permanently removed. By switching entirely to procedural generation, the tool is dramatically lighter, faster, and strictly on-script - no more rambling lines, misinterpreted events, or memory eating local model overhead.

### Non-Negotiable Core Mandates:
- **ENHANCE gameplay, but NOT at the EXPENSE of gameplay.** Hardware constraints are strictly enforced by design - no GPU needed or used.
- **Procedural Variety:** Instead of hearing the exact same two-word notification for another ten years, every trigger pulls from curated phrase pools and swaps in a freshly generated `.wem` file.
- **Local files ONLY.** No cloud processing; TTS models and audio assets are stored and run locally.
- **100% Open Source.** Absolutely no proprietary software used or included. All source code is publicly accessible with permissive licensing. Fork the code over as you will with this author's blessing and support.
- **Absolutely Free.** Absolutely no paid API subscription keys or associated costs.

## How the Tech Works

When No Man's Sky plays an audio file, it reads the physical file it finds inside your mod directory *at the moment it needs it*. The game appears to load the existence and location of the audio file - it does NOT preload the voice file itself when it launches. It accesses and plays the file **EACH TIME** the game calls for that specific `.wem` file block, then immediately releases it until called again.

The process is nearly identical to my original implementation, only faster and leaner:
1. The game accesses a `.wem` file inside your mod folder.
2. The watcher script detects the file access and immediately swaps in a newly generated replacement from your background cache.
3. The procedural engine assembles a fresh line from `data/procedural/consolidated.json` (no LLM inference required), renders it through Kokoro ONNX + DSP, compiles it to `.wem`, and replenishes the cache while you keep playing.

Because procedural generation is instantaneous compared to running a language model, lines are concise, predictable, and always match the actual event - even when mass-selling stacks of items at a space station terminal. No more repetitive *"Units Received. Units Received. Units Received."*

## Key Features
- **All-Procedural Line Engine:** Fast, lightweight, deterministic structure built on curated word and sentence fragment pools in `consolidated.json`. Zero LLM overhead, zero rambling, zero off-the-rails interpretations.
- **Interface converted to Localization:** Language packs can still be added or modified. The mod ships with a small selection of starter languages in the `data/localization` folder. Both the installer and the interface scan this folder on startup and display any valid languages as selections to choose from. The installer updates your user configuration to the selected language so the interface automatically opens into it. Any issues fall back to English (`en_us`). Note that at this time, localization only applies to the interface text, not the language used by the suit voice. Any included non-English localization files were created with AI assistance, so results may be unexpected or inaccurate; user-edited localization files and additional language packs are welcome.
- **Fully converted to Kokoro ONNX:** TTS processing is fast, efficient, and has both Male and Female base voices to choose from.
- **Centralized Control Dashboard:** A configuration interface to launch and quit the tool, customize player name, adjust mod directory monitoring timings, manage your quick-cache, or fine-tune voice processing effects.
- **Standalone Architecture:** The Audiokinetic Wwise SDK requirement has been completely replaced by an open-source converter. No software accounts, corporate registration, or heavy background installations are required.
- **Open-Source Audio Converter:** The installer retrieves the WEM converter from its separate project repository; its executable is not bundled in the source.
- **Pure-Python DSP Matrix Engine:** `ffmpeg` requirements and subprocess loops have been removed. Volume gain, sentence tempo stretching, and other adjustments are handled entirely in-memory via single-pass NumPy matrix math.
- **Dedicated Update Panel:** Update through a top-level panel for immediate user-initiated version checks and file updates.
- **Stateful Quick Cache System:** Thread-isolated background queue managers top up caches and handle file locks without interfering with the game.
- **Protected VRAM Performance:** Runs lightweight TTS on CPU threads, leaving your GPU completely free to push maximum frame rates to the game.
- **Integrated Token-based Debugging System:** Generated Debug Tokens can be used on the Debug panel within the main interface to access explanations, advice, and relevant settings for immediate resolution. A direct link to the GitHub Issues page is also provided. Log files are *NOT* transmitted automatically. If the debug tab is unavailable, a verbose description is presented for support purposes.

### Persistent User Configuration
Profile information and voice customizations are saved to `config/user_customization.json`. System settings such as paths, cache limits, and runtime attributes are saved in `config/environment_config.json`. These settings persist through updates. First-time installs ship with default files for both to ensure values are included for initial startup and as backups if customized files become unusable.

- **First-Time Installation:** If the user configuration files do not exist on disk, the setup script initializes them with default values.
- **Upgrading the Mod:** If your custom settings files already exist, the engine preserves them untouched. If new keys or fields are introduced, defaults are used until you adjust them.
- **Power-User Manipulation:** These files can be edited directly with a plain-text editor. Be careful.

## Examples of Dynamic Output Variations

- **Original Game Wording:** *Extreme conditions detected*
  - ↳ *Alert! Extreme heat conditions detected.*
  - ↳ *Warning! Hazardous atmospheric scorching confirmed.*
  - ↳ *Telemetry! Severe planetary heat conditions registered.*

- **Original Game Wording:** *Shield protection falling*
  - ↳ *Caution! Shield protection falling.*
  - ↳ *Notice! Deflector shielding decreasing.*

## Current Verified Limitations

- **Mod Conflicts:** Completely incompatible with traditional static suit voice mods that drop pre-recorded audio `.wem` files directly into your standard game `MODS` folder. Remove and back up any previous files you may have in `DYNAMIC_SUIT_VOICE\AUDIO\WINDOWS\MEDIA\ENGLISH(US)` lest they be overwritten and lost forever.
- **Voice Clone Capability:** Unsupported at this time as I have an aversion to getting strongly worded letters from Morgan Freeman's lawyers.

## Installation & Deployment

### Install
*Please observe that the previous ONE CLICK INSTALL method has been removed for security and safety reasons, and to appease file safety checkers.*<br>
*Notice that as of this time, due to specific requirements in use, Python 3.11 is the only Python version officially supported.*<br>
<br>
**Git:** Required during installation to retrieve the open-source `wav2wem` audio converter and to enable in-app updates via the Control Deck. Download and install Git from [git-scm.com](https://git-scm.com) before running the installer.<br><br>
Install Python 3.11, extract the download, open a terminal in the extracted project folder, and run:
```powershell
py -3.11 installer.py
```
Choose the language for the installer to use. This choice will also be saved to your user configuration for initial startup of the interface deck.<br>
Choose **Automatic Mode** for a streamlined setup, or run the installer steps individually with pauses for confirmation. The installer creates its isolated `venv`, installs dependencies, prepares the local assets, and creates desktop shortcuts.

### Launching the DSV Control Deck
Double-click the generated desktop shortcut to open the unified Qt control deck. Use **ENGAGE AI CORE** to start monitoring your game directory. Closing the window with X hides it in the system tray; choose **Show Control Deck** to reopen it, or click **CLOSE EVERYTHING** to shut down all related processes and exit the application. You can also close everything with a dedicated button at the bottom left within the main interface window.

Configure your **Iteration Designation**, audio presets, and system settings across the layout slots without editing source code. **Save & Minimize** saves settings and immediately hides the window in the tray; **Apply Changes** saves and leaves the control deck open.

### Enhanced Debug Support
Open the **Debug** panel and review recently logged events, or manually enter a Debug token to see its explanation, likely causes, and suggested repair steps. Pre-calibrated tokens automatically render their associated repair widget (such as Paths) right next to your text readout for immediate review and repair.

Unexpected exceptions receive a `DSV-xxx` incident token. The matching traceback is saved locally in `logs/debug_reports.jsonl` and can be viewed directly in the interface by selecting it in the dropdown list.

**QOL Automation:** The moment an exception popup or error signature is produced by the logging core, the issue is made accessible to the Debug panel. Navigate directly to the Debug panel and select it from the dropdown list of recently logged events. Review and redact any personal details before sharing in a GitHub issue. The **Open GitHub issues** button only opens the Issues page in the repository; it does not submit a report, autofill fields, or search for related issues. **If the Debug Tab is not accessible,** the entire traceback will be presented - select and copy snippets or use `Copy to Clipboard`.

### Standalone Update Tab and Git Operations
The dedicated **Updates Tab** manages workflows out in the open without relying on third-party server approval delays:

- **Live Ecosystem Status Label:** The text reporter right above your actions panel changes continuously to show step-by-step progress of your network actions (e.g. `Connecting to forge registry...`, `Fetching snapshot...`, etc.).
- **Git-tracked install:** Check the configured GitHub branch, convert a zip-extracted install to a tracked repository, and pull updates when local project files can be safely fast-forwarded. Conversion does not replace existing project files. Local project edits block a pull rather than being overwritten. (`user_customization.json` and `environment_config.json` are NOT tracked, to ensure they are not overwritten.)

Update checks and downloads are user-initiated through the Updates panel; the application does not update itself automatically. The repository URL and branch are configuration values in `config/environment_config.json` for advanced users who might want to fork the repository.

## Legacy LLM Users

Still want to keep using the local LLM? No problem - just **do not update**, or it will switch your installation over to the procedural v2.0+ architecture.

- The release titled **Legacy Dynamic LLM Generation** contains the most recent stable LLM-powered version.
- Every release after that (v2.0.0 and onward) is **procedural only**, with the LLM backend permanently removed.
- All active development and future updates are focused exclusively on the procedural version.  The LLM version still works - it will just not be developed further.

## Future Framework Roadmap Ideas
- **Interface Localization Support:** Complete!
- **Consolidated Word Pools:** Streamline shared fragment pools across similar WEM events while keeping WEM-specific pools guaranteed for unique terms.  This will make it easier to edit and add new elements.
- **Multiple Profiles:** Allow users to name and store their own created configurations and audio presets.
- **User Config Backup:** Define a storage location outside the project structure to ensure user-created files are protected even if extinction-level events occur.

## Licensing & Third-Party Open Source Attributions

Distributed fully open-source under the MIT License. See `LICENSE` for details.

* **`wav2wem` Audio Converter:** The installer retrieves the converter from the separate project repository. Review its source, build instructions, and license at [Bob-Harper/wav2wem](https://github.com/Bob-Harper/wav2wem), forked from [pas2k/wav2wem](https://github.com/pas2k/wav2wem).

## Special Acknowledgments
- **[EternalLeo](https://github.com/EternalLeo):** The excellent [sound2wem](https://github.com/EternalLeo/sound2wem) utility which acted as the springboard to launch this project and provided the original proof of concept. This project would not exist without his efforts, research, and generosity.
- **[Kilvoctu](https://github.com/Kilvoctu):** Excellent contributions, thank you for giving me much to ponder and helping elevate the codebase.
- **The Nexus Mods Suit Audio Community:** Gratitude to all original voice modders and commenters whose forum feedback helped isolate the exact filesystem directories and behaviours that make this possible.
- **Sean Murray & Hello Games:** Deep thanks for crafting the definitive cosmic sandbox universe we waited all these years to explore.
