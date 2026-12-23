# Dynamic No Man’s Sky Suit Voice Mod — Advanced Options FAQ

## Can I use a different OS?
Short answer: Likely. Maybe? NO IDEA!

Longer answer: There are some people considering if not actively working on a Linux implementation. If they ever report back with success, you can bet it will be announced. All of my development and testing is on Windows 11. Python itself is portable, and the core generation logic ("swap out file, generate a new one, cache it for next time") is straightforward.

However, getting the watcher to reliably *detect* the game accessing a `.wem` file in the mods folder is OS-specific. Standard file-access timestamps (`st_atime`) don't work reliably anymore - at least not on WIndows - so this project uses Windows Kernel Level-1 Oplocks (`CreateFileW` / `DeviceIoControl`) to catch the game opening the file. Porting that tripwire mechanism to Linux/Proton or macOS will require more knowledgeable heads than mine. Check the Discussions tab on the Nexus Mods page—there is already some conversation happening around this exact topic.

## Can I use a different voice generation model/package/online API/whatever? I hate the way this one sounds.
First, check the **Audio Modifiers** and **Audio Models** tabs inside the DSV Control Deck. The mod now uses **Kokoro-82M (ONNX)**, which loads into memory very quickly and comes with 28 distinct built-in English voice identities (`am_adam`, `af_bella`, `bf_emma`, etc.) plus decoupled real-time DSP sliders for pitch, pacing, throat size (formants), and robotic ring modulation. You can dial in anything from a clinical ship computer to a paranoid, angry space drill sergeant without downloading anything external.

If you *still* want to rip it out and use a completely different TTS package or online API, the same modularity rule applies: swap out the generation step in `tts_utils.py`, accept the text string, and output a valid 44.1kHz `.wav` file for the converter to pick up. "Wait what?" If you can follow all that, great, have at it. I'll even try to help. It took only an hour to convert from LLM use to procedural generation. The actual code to *do* the procedural took longer—but telling the rest of the existing structure to use that instead of LLM took about an hour, including testing. Each step of the process has a single job—this means swapping out individual elements can be pretty painless.

## What about the `.wem` converter?
We now use a standalone conversion tool that works without requiring Audiokinetic Wwise or massive project directories. I forked `wav2wem` and decoupled the extra executables that were bundled inside for transparency and to eliminate false-positive antivirus flags. If someone finds an even faster or cleaner CLI converter, please let me know. For now, `wav2wem` is the best solution.

## I don't like the voice lines.
You can inspect and edit the base transcriptions, categories, and intents inside `data/procedural/consolidated.json`. If you start scrolling through, it won't take long to see how it all fits together.

## But what about (insert something not covered here)?
Work in progress. So much WIP. Not covered? Ask, and you'll get some form of answer. It might get added to this FAQ, thrown onto the roadmap, or met with a polite *"that's neat, but..."* Who knows.
