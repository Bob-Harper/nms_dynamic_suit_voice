# pipeline\nms_dynamic_suit_voice_pipeline.py
from pipeline.localization import t
from time import sleep

from .quick_cache import QuickCacheEngine
from .debug_support import record_exception

def watch_wems(engine, config):

    # --- PHASE 1: Initialize Kokoro-TTS Engine ---
    if not engine.running:
        return
    engine.update_status("PIPELINE_NOTIFICATION_002")

    qce = QuickCacheEngine(config)

    if not engine.running:
        return
    from kokoro_onnx import Kokoro
    import onnxruntime as ort
    ort.set_default_logger_severity(3)  # 0:Verbose, 1:Info, 2:Warning, 3:Error

    model_path = config.tts_model
    voices_path = config.tts_voice_bin

    config.tts_model = Kokoro(str(model_path), str(voices_path))

    # --- PHASE 3: Verify Filesystem Watches ---
    if not engine.running:
        return
    engine.update_status("PIPELINE_NOTIFICATION_004") # "Verifying Directories"
    mod_dir = config.mod_dir
    if not mod_dir or not mod_dir.exists():
        raise FileNotFoundError(f"Mod directory does not exist: {mod_dir}")

    # --- PHASE 4: Initialization Complete, Launch Oplock Watch ---
    engine.update_status("Ready", is_ready=True)

    from .oplock_watch import OplockWatch
    watcher = OplockWatch()

    # Map out the file list matching active intent tracking targets
    tracked_ids = [
        f3.stem for f3 in mod_dir.glob("*.wem")
    ]

    watcher.set_target(mod_dir, tracked_ids)
    print(t("PIPELINE_NOTIFICATION_005", tracked_ids=tracked_ids))

    while engine.running:
        try:
            # Periodically re-arm broken lock handles or fresh files just swapped
            watcher.maintain(tries=12)

            # Passively listen for kernel lock break signals
            broken_ids = watcher.poll_ack(timeout=0.05)

            for wem_id in broken_ids:
                # Thread-safe log dispatch pipes kernel events straight onto the console tab view  ## BROKEN, TRYING AGAIN LATER
                if hasattr(config, "ui_console") and config.ui_console is not None:
                    config.ui_console.append_log_signal.emit(t("PIPELINE_NOTIFICATION_006", wem_id=wem_id))

                cached_file = qce.get_cached_wem(wem_id)
                if cached_file is None:
                    continue

                watcher.suppress(wem_id, seconds=0.5)
                moved_file = qce.move_cachedfile_to_mod_dir(cached_file, mod_dir, wem_id)

                if moved_file is not None:
                    # Signal successful dynamic asset injection directly onto the text stream
                    if hasattr(config, "ui_console") and config.ui_console is not None:
                        config.ui_console.append_log_signal.emit(t("PIPELINE_NOTIFICATION_007", wem_id=wem_id))
                    watcher.rearm(wem_id)

        except Exception as w_e:
            token = record_exception(
                w_e,
                "Oplock watch event loop execution failure",
                related_token="OPLOCK_WATCH_ERR",
            )
            print(f"DEBUG TOKEN = OPLOCK_WATCH_ERR >> Oplock stream error: {w_e} | ID: {token}")
            sleep(0.1)

    # release when the engine stops
    watcher.close()
