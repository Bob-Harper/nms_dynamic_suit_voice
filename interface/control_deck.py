# interface/control_deck.py
import os
import sys
import json
import importlib
import hashlib
import threading
import tempfile
from pathlib import Path
import warnings

# Observe there are some elements normally handled by SuitVoiceConfig but need to resolve BEFORE it is loaded.
# This is okay, to ensure fast loading interface and tray icon.

# Force python to ignore all UserWarnings and deprecation noise coming from third-party libraries globally
os.environ["PYTHONWARNINGS"] = "ignore"
# Force-align the execution context to look back up at the main mod root folder
project_root = Path(__file__).parent.parent.absolute()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from PySide6.QtCore import QObject, Qt, QLockFile, QThread, Signal, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QPushButton, QMessageBox, QLabel, QFrame, QProgressBar,
    QMenu, QSystemTrayIcon, QTextEdit
)
from interface.panels.widgets.config_io import write_json_atomic
from pipeline.debug_support import (
    debug_error_message,
    install_exception_hooks,
    record_exception,
)
from pipeline.localization import t


class StreamRedirector(QObject):
    """Thread-safe stdout tee that mirrors print() statements into the Control Deck header."""
    text_written = Signal(str)

    def __init__(self, original_stream):
        super().__init__()
        self._original = original_stream
        self._buffer = ""

    def write(self, text: str):
        if self._original is not None:
            try:
                self._original.write(text)
            except Exception:
                pass
        if not text:
            return
        self._buffer += text
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            cleaned = line.strip()
            if cleaned:
                self.text_written.emit(cleaned)

    def flush(self):
        if self._original is not None:
            try:
                self._original.flush()
            except Exception:
                pass


class ConfigLoaderWorker(QThread):
    """Asynchronously loads the heavy SuitVoiceConfig configurations off the UI thread."""
    config_loaded_signal = Signal(object)
    config_failed_signal = Signal(str)

    def run(self):
        print(f"[LAUNCHER BACKGROUND]: {t('UI_DECK_INIT_001')}")
        try:
            from pipeline.config import SuitVoiceConfig
            config_instance = SuitVoiceConfig(init_llm=False)
        except Exception as error:
            self.config_failed_signal.emit(
                debug_error_message(error, t("UI_DECK_INIT_002"), include_details=True)
            )
            return
        self.config_loaded_signal.emit(config_instance)


class ExosuitEngineThread(QThread):
    """Runs core No Man's Sky filewatcher loop as a worker thread."""
    engine_log_signal = Signal(str)
    status_signal = Signal(str, bool)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.running = True
        self.stop_event = threading.Event()

    def run(self):
        try:
            from pipeline.nms_dynamic_suit_voice_pipeline import watch_wems
            watch_wems(self, self.config)
        except Exception as error:
            self.engine_log_signal.emit(
                debug_error_message(error, t("UI_DECK_INIT_003"))
            )

    def update_status(self, message, is_ready=False):
        self.status_signal.emit(message, is_ready)


class ControlDeckDashboard(QMainWindow):
    def __init__(self):
        super().__init__()

        from pipeline.config import SuitVoiceConfig
        v_sig = SuitVoiceConfig.get_version_signature()

        env_path = project_root / "config" / "environment_config.json"
        with open(env_path, "r", encoding="utf-8") as f:
            env_data = json.load(f)

        icon_path_value = env_data["paths"]["icon_image"].strip('"')
        self.tray_icon_path = Path(icon_path_value)
        if not self.tray_icon_path.is_absolute():
            self.tray_icon_path = project_root / self.tray_icon_path
        if not self.tray_icon_path.exists():
            raise FileNotFoundError(
                t("UI_DECK_INIT_004", path=self.tray_icon_path)
            )

        self.setWindowTitle(f"{t('UI_DECK_INIT_005')} [{v_sig}]")

        self.resize(960, 850)
        self.setMinimumSize(640, 500)

        self.config = None
        self.engine_thread = None
        self.loader_thread = None
        self._quit_requested = False
        self._allow_close = False
        self._tray_notice_shown = False
        self._engine_error_message = None
        self.notebook = QTabWidget()

        # RUN VISUALS FIRST: Build the UI widgets immediately so they are ready to paint
        self.init_ui()
        self._setup_system_tray()

        # KICK OFF BACKGROUND INITIALIZATION DELAYED
        # Triggers 50ms after the window frame draws, keeping the startup completely unblocked
        QTimer.singleShot(50, self.launch_background_config_loader)

    def _set_status(self, status_key: str, color: str):
        status_text = t("UI_DECK_INIT_000", status=t(status_key))
        self.status_badge.setText(status_text)
        self.status_badge.setStyleSheet(
            f"font-family: 'Consolas', monospace; font-size: 11px; "
            f"color: {color}; font-weight: bold;"
        )

    def init_ui(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #0c0c0e; }
            QTabWidget::pane { border: 1px solid #1f2430; background-color: #141923; border-radius: 4px; }
            QTabBar::tab {
                background-color: #10141d;
                color: #5c6773;
                border: 1px solid #1f2430;
                padding: 10px 20px;
                font-family: 'Consolas', monospace;
            }
            QTabBar::tab:selected { background-color: #141923; color: #ffaa00; font-weight: bold; }
            QFrame#HeaderCard { background-color: #10141d; border: 1px solid #1f2430; border-radius: 6px; }
            QPushButton { background-color: #1b2230; border: 1px solid #2b384e; border-radius: 4px; color: #ffffff; padding: 8px 16px; font-weight: bold; }
            QPushButton:hover { background-color: #242f44; border-color: #ffaa00; }
            QLabel { color: #ffffff; font-family: 'Segoe UI', sans-serif; }
        """)

        self.central_container = QWidget()
        self.setCentralWidget(self.central_container)
        self.main_layout = QVBoxLayout(self.central_container)
        self.main_layout.setContentsMargins(15, 15, 15, 15)
        self.main_layout.setSpacing(15)

        header_card = QFrame()
        header_card.setObjectName("HeaderCard")
        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(20, 15, 20, 15)
        header_layout.setSpacing(15)

        status_text_layout = QVBoxLayout()
        system_title = QLabel(t("UI_DECK_INIT_006"))
        system_title.setStyleSheet("font-family: 'Consolas', monospace; font-size: 15px; font-weight: bold; color: #ffffff;")

        self.status_badge = QLabel()
        self._set_status("UI_DECK_INIT_007", "#ffaa00")

        status_text_layout.addWidget(system_title)
        status_text_layout.addWidget(self.status_badge)
        header_layout.addLayout(status_text_layout)

        self.telemetry_readout = QTextEdit()
        self.telemetry_readout.setReadOnly(True)
        self.telemetry_readout.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.telemetry_readout.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.telemetry_readout.document().setMaximumBlockCount(150)
        self.telemetry_readout.setFixedHeight(54)
        self.telemetry_readout.setStyleSheet("""
            QTextEdit {
                background-color: #0c0c0e;
                border: 1px solid #1f2430;
                border-radius: 4px;
                color: #00ff66;
                font-family: 'Consolas', monospace;
                font-size: 11px;
                padding: 3px 8px;
            }
        """)
        self.telemetry_readout.append(f">> {t('UI_DECK_INIT_008')}")
        header_layout.addWidget(self.telemetry_readout, stretch=1)

        self._stdout_redirector = StreamRedirector(sys.__stdout__)
        self._stdout_redirector.text_written.connect(self._append_telemetry_line)
        sys.stdout = self._stdout_redirector
        self.append_log_signal = self._stdout_redirector.text_written

        self.launch_btn = QPushButton(t("UI_DECK_INIT_009"))
        self.launch_btn.setEnabled(False)
        self.launch_btn.setStyleSheet("background-color: #222225; border: 1px solid #444448; color: #66666d; padding: 10px 20px;")
        header_layout.addWidget(self.launch_btn)
        self.main_layout.addWidget(header_card)

        # Loading Panel: Shows up instantly with the window to provide visual feedback
        self.loading_panel = QFrame()
        self.loading_panel.setStyleSheet("background-color: #10141d; border: 1px solid #1f2430; border-radius: 4px;")
        load_layout = QVBoxLayout(self.loading_panel)
        load_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.loading_msg = QLabel(t("UI_DECK_INIT_010"))
        self.loading_msg.setWordWrap(True)
        self.loading_msg.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.loading_msg.setMaximumWidth(760)
        self.loading_msg.setStyleSheet(
            "font-family: 'Consolas', monospace; color: #ffaa00; font-size: 12px;"
        )

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setFixedWidth(350)
        self.progress_bar.setStyleSheet("QProgressBar::chunk { background-color: #ffaa00; }")

        self._copy_btn_base_style = (
            "QPushButton { background-color: #1f2430; color: #e6edf3; border: 1px solid #3b4252;"
            " border-radius: 4px; padding: 6px 12px; font-family: 'Consolas', monospace; }"
            "QPushButton:hover { background-color: #2e3440; }"
        )
        self._copy_btn_flash_style = (
            "QPushButton { background-color: #2e7d32; color: #ffffff; border: 1px solid #66bb6a;"
            " border-radius: 4px; padding: 6px 12px; font-family: 'Consolas', monospace; }"
        )
        self._copy_btn_default_text = t("UI_DECK_INIT_016")  # or "Copy Error Message"
        self._copy_flash_active = False

        self.copy_error_btn = QPushButton(self._copy_btn_default_text)
        self.copy_error_btn.setStyleSheet(self._copy_btn_base_style)
        self.copy_error_btn.clicked.connect(self._copy_loading_error_to_clipboard)
        self.copy_error_btn.hide()

        load_layout.addWidget(self.loading_msg, alignment=Qt.AlignmentFlag.AlignCenter)
        load_layout.addWidget(self.progress_bar, alignment=Qt.AlignmentFlag.AlignCenter)
        load_layout.addWidget(self.copy_error_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self.main_layout.addWidget(self.loading_panel, stretch=1)

    def _append_telemetry_line(self, line: str):
        self.telemetry_readout.append(f">> {line}")
        sb = self.telemetry_readout.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _setup_system_tray(self):
        self.tray_icon = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self.tray_icon = QSystemTrayIcon(QIcon(str(self.tray_icon_path)), self)
        self.tray_icon.setToolTip(t("UI_DECK_INIT_005"))
        tray_menu = QMenu(self)
        show_action = QAction(t("UI_DECK_INIT_011"), self)
        show_action.triggered.connect(self.show_window)
        quit_action = QAction(t("UI_DECK_INIT_012"), self)
        quit_action.triggered.connect(self.quit_application)
        tray_menu.addAction(show_action)
        tray_menu.addSeparator()
        tray_menu.addAction(quit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_window()

    def launch_background_config_loader(self):
        self.loader_thread = ConfigLoaderWorker()
        self.loader_thread.config_loaded_signal.connect(self.on_config_loading_complete)
        self.loader_thread.config_failed_signal.connect(
            self.on_config_loading_failed
        )
        self.loader_thread.finished.connect(self._finish_shutdown_if_requested)
        self.loader_thread.start()

    def _reset_copy_button_flash(self):
        self._copy_flash_active = False
        self.copy_error_btn.setText(self._copy_btn_default_text)
        self.copy_error_btn.setStyleSheet(self._copy_btn_base_style)

    def _copy_loading_error_to_clipboard(self):
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.loading_msg.text())
        self._copy_flash_active = True
        self.copy_error_btn.setText("Copied!")
        self.copy_error_btn.setStyleSheet(self._copy_btn_flash_style)
        QTimer.singleShot(300, self._reset_copy_button_flash)

    def on_config_loading_failed(self, error):
        if self._quit_requested:
            return
        full_msg = f"{t('UI_DECK_INIT_013')}: {error}"
        self.loading_msg.setText(full_msg)
        self.loading_msg.setStyleSheet(
            "font-family: 'Consolas', monospace; color: #ff5555; font-size: 12px;"
        )
        self.progress_bar.hide()
        self.copy_error_btn.show()
        self._set_status("UI_DECK_INIT_014", "#ff3333")
        QMessageBox.critical(
            self,
            t("UI_DECK_INIT_013"),
            t("UI_DECK_INIT_015", error=error),
        )

    def on_config_loading_complete(self, config_instance):
        if self._quit_requested:
            return
        self.config = config_instance
        self.config.ui_console = self

        # Clean up loading panel visual stubs
        self.main_layout.removeWidget(self.loading_panel)
        self.loading_panel.deleteLater()

        # Swap in the interactive tab matrix notebook
        self.main_layout.addWidget(self.notebook, stretch=1)

        button_frame = QWidget()
        btn_layout = QHBoxLayout(button_frame)
        btn_layout.setContentsMargins(0, 5, 0, 0)

        # MASTER KILL-SWITCH BUTTON: Anchor it on the far left side to avoid accidental presses
        close_everything_btn = QPushButton(t("UI_DECK_INIT_016"))
        close_everything_btn.setStyleSheet("""
            QPushButton {
                background-color: #551111;
                border: 1px solid #ff3333;
                color: #ffffff;
                padding: 8px 16px;
                min-width: 120px;
                font-family: 'Consolas', monospace;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #772222;
                border-color: #ffffff;
            }
        """)
        close_everything_btn.clicked.connect(self.quit_application)
        btn_layout.addWidget(close_everything_btn)

        # Push standard window options to the right-hand margin
        btn_layout.addStretch()

        cancel_btn = QPushButton(t("UI_DECK_INIT_017"))
        cancel_btn.clicked.connect(self.close)
        apply_btn = QPushButton(t("UI_DECK_INIT_018"))
        apply_btn.clicked.connect(self.apply_preferences)
        save_close_btn = QPushButton(t("UI_DECK_INIT_019"))
        save_close_btn.clicked.connect(self.save_and_close)

        button_style = """
            QPushButton { background-color: #1b2230; border: 1px solid #2b384e; border-radius: 4px; color: #ffffff; padding: 8px 16px; min-width: 90px; }
            QPushButton:hover { background-color: #242f44; border-color: #ffaa00; }
        """
        cancel_btn.setStyleSheet(button_style)
        apply_btn.setStyleSheet(button_style)
        save_close_btn.setStyleSheet("background-color: #005588; border: 1px solid #00aaff; color: white; padding: 8px 16px; min-width: 90px;")

        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(apply_btn)
        btn_layout.addWidget(save_close_btn)
        self.main_layout.addWidget(button_frame)

        self._set_status("UI_DECK_INIT_020", "#ff3333")

        self.launch_btn.setEnabled(True)
        self.launch_btn.setStyleSheet("""
            QPushButton { background-color: #885500; border: 1px solid #ffaa00; color: #ffffff; font-size: 12px; padding: 10px 20px; }
            QPushButton:hover { background-color: #aa7700; }
        """)
        self.launch_btn.clicked.connect(self.toggle_engine_state)

        # Scan and load layout panels now that self.config exists
        self.discover_and_mount_panels()

    def toggle_engine_state(self):
        if self._quit_requested:
            return

        if self.engine_thread is not None and self.engine_thread.isRunning():
            self.engine_thread.running = False
            self.engine_thread.stop_event.set()
            self._set_status("UI_DECK_INIT_021", "#ffaa00")
            self.launch_btn.setEnabled(False)
            return

        self._engine_error_message = None
        self._set_status("UI_DECK_INIT_022", "#ffaa00")
        self.launch_btn.setText(t("UI_DECK_INIT_023"))
        self.launch_btn.setEnabled(True)
        self.launch_btn.setStyleSheet(
            "background-color: #551111; border: 1px solid #ff3333; "
            "color: white; font-size: 12px; padding: 10px 20px;"
        )
        self.engine_thread = ExosuitEngineThread(self.config)
        self.engine_thread.status_signal.connect(self._on_engine_status)
        self.engine_thread.engine_log_signal.connect(self._on_engine_error)
        self.engine_thread.finished.connect(self._on_engine_finished)
        self.engine_thread.start()

    def _on_engine_status(self, message, is_ready):
        if self._quit_requested:
            return
        color = "#00ff66" if is_ready else "#ffaa00"
        self.status_badge.setText(t("UI_DECK_INIT_000", status=message.upper()))
        self.status_badge.setStyleSheet(
            f"font-family: 'Consolas', monospace; font-size: 11px; "
            f"color: {color}; font-weight: bold;"
        )
        if self.tray_icon is not None:
            self.tray_icon.setToolTip(f"{t('UI_DECK_INIT_005')} - {message}")

    def _on_engine_error(self, message):
        self._engine_error_message = message
        self._set_status("UI_DECK_INIT_024", "#ff3333")
        if self.tray_icon is not None:
            self.tray_icon.showMessage(
                t("UI_DECK_INIT_005"),
                message,
                QSystemTrayIcon.MessageIcon.Critical,
            )

    def _on_engine_finished(self):
        self.engine_thread = None
        if self._quit_requested:
            self._finish_shutdown_if_requested()
            return

        self.launch_btn.setEnabled(True)
        self.launch_btn.setText(t("UI_DECK_INIT_009"))
        self.launch_btn.setStyleSheet("""
            QPushButton { background-color: #885500; border: 1px solid #ffaa00; color: #ffffff; font-size: 12px; padding: 10px 20px; }
            QPushButton:hover { background-color: #aa7700; }
        """)
        if self._engine_error_message:
            self._set_status("UI_DECK_INIT_024", "#ff3333")
            return
        self._set_status("UI_DECK_INIT_020", "#ff3333")

    def quit_application(self):
        self._quit_requested = True
        self.launch_btn.setEnabled(False)
        self._set_status("UI_DECK_INIT_025", "#ffaa00")
        if self.engine_thread is not None:
            self.engine_thread.running = False
            self.engine_thread.stop_event.set()
        self._finish_shutdown_if_requested()

    def _finish_shutdown_if_requested(self):
        if not self._quit_requested:
            return
        if self.loader_thread is not None and self.loader_thread.isRunning():
            return
        if self.engine_thread is not None and self.engine_thread.isRunning():
            return

        self._allow_close = True
        sys.stdout = sys.__stdout__
        if self.tray_icon is not None:
            self.tray_icon.hide()
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def closeEvent(self, event):
        if self._allow_close:
            event.accept()
            return
        if self.tray_icon is not None and self.tray_icon.isVisible():
            self.hide()
            event.ignore()
            if not self._tray_notice_shown:
                self.tray_icon.showMessage(
                    t("UI_DECK_INIT_005"),
                    t("UI_DECK_INIT_026"),
                    QSystemTrayIcon.MessageIcon.Information,
                )
                self._tray_notice_shown = True
            return

        event.ignore()
        self.quit_application()

    def discover_and_mount_panels(self):
        panels_dir = Path(__file__).parent / "panels"
        if not panels_dir.exists():
            return

        layout_cfg = getattr(self.config, "panel_customization", None) or {}

        pinned_first = layout_cfg.get("pinned_first", ["panel_profile"])
        ordered_stems = layout_cfg.get("panel_order", [])
        pinned_last = layout_cfg.get("pinned_last", ["panel_debug"])
        title_overrides = layout_cfg.get(
            "title_overrides",
            {"panel_profile": "User Profile", "panel_audio": "Audio Modifiers"},
        )

        available_files = {fp.stem: fp for fp in panels_dir.glob("panel_*.py")}

        # 1. Pinned-first panels (always page 1)
        mount_queue = [stem for stem in pinned_first if stem in available_files]

        # 2. Explicitly ordered middle panels
        for stem in ordered_stems:
            if stem in available_files and stem not in mount_queue and stem not in pinned_last:
                mount_queue.append(stem)

        # 3. Any unlisted panels next (alphabetical, before pinned_last)
        unlisted = sorted(
            stem for stem in available_files
            if stem not in mount_queue and stem not in pinned_last
        )
        mount_queue.extend(unlisted)

        # 4. Pinned-last panels (always final page)
        for stem in pinned_last:
            if stem in available_files and stem not in mount_queue:
                mount_queue.append(stem)

        for module_name in mount_queue:
            try:
                imported_module = importlib.import_module(
                    f"interface.panels.{module_name}"
                )
                words = [w for w in module_name.split('_')[1:] if not w.isdigit()]
                class_name = "".join(w.capitalize() for w in words) + "Panel"
                panel_class = getattr(imported_module, class_name, None)

                if not panel_class:
                    detail = t(
                        "UI_DECK_INIT_027",
                        class_name=class_name,
                        module_name=module_name,
                    )
                    print(f"{t('UI_DECK_INIT_029')} {detail}")
                    continue

                default_title = " ".join(w.capitalize() for w in words)
                override_key = f"title_overrides.{module_name}"
                translated_title = t(override_key)
                display_title = (
                    translated_title
                    if translated_title != override_key
                    else default_title
                )

                panel_instance = panel_class(self.config)
                self.notebook.addTab(panel_instance, display_title)

                if class_name == "ConsolePanel":
                    self.active_console_signal = panel_instance.log_signal

                if hasattr(panel_instance, "settings_requested"):
                    panel_instance.settings_requested.connect(
                        self._open_debug_settings
                    )

            except Exception as load_err:
                message = debug_error_message(
                    load_err, t("UI_DECK_INIT_028", module_name=module_name, include_details=True)
                )
                print(f"{t('UI_DECK_INIT_029')} {message}")

    def _open_debug_settings(self, target):
        panel_name, _, section = target.partition("/")
        matched_index = -1

        # Search for the target tab string
        for index in range(self.notebook.count()):
            if self.notebook.tabText(index).casefold() == panel_name.casefold():
                matched_index = index
                break

        # If a real match was locked into the indicator, execute the settings shift
        if matched_index != -1:
            panel = self.notebook.widget(matched_index)
            self.notebook.setCurrentIndex(matched_index)

            if panel is not None and section:
                # Use getattr to dynamic-link the call
                request_func = getattr(panel, "request_settings", None)
                if request_func is not None:
                    request_func(section)
            return

        # Fallback: If no match was ever found, the code hits this boundary line
        QMessageBox.warning(
            self,
            t("UI_DECK_INIT_030"),
            t("UI_DECK_INIT_031", panel_name=panel_name),
        )

    def gather_all_panel_data(self):
        for i in range(self.notebook.count()):
            panel_widget = self.notebook.widget(i)
            if panel_widget is not None and hasattr(panel_widget, "gather_settings"):
                getattr(panel_widget, "gather_settings")()

    def apply_preferences(self):
        if self.config is None:
            QMessageBox.warning(
                self, t("UI_DECK_INIT_032"), t("UI_DECK_INIT_033")
            )
            return

        try:
            self.gather_all_panel_data()
            self._save_configuration_files()
            QMessageBox.information(
                self,
                t("UI_DECK_INIT_034"),
                t("UI_DECK_INIT_035"),
            )
        except Exception as e:
            message = debug_error_message(e, t("UI_DECK_INIT_036"), include_details=True)
            QMessageBox.critical(
                self,
                t("UI_DECK_INIT_040"),
                t("UI_DECK_INIT_037", message=message),
            )

    def save_and_close(self):
        if self.config is None:
            self.close()
            return

        try:
            self.gather_all_panel_data()
            self._save_configuration_files()
            QMessageBox.information(
                self,
                t("UI_DECK_INIT_034"),
                t("UI_DECK_INIT_038"),
            )
            self.close()
        except Exception as e:
            message = debug_error_message(e, t("UI_DECK_INIT_039"), include_details=True)
            QMessageBox.critical(
                self,
                t("UI_DECK_INIT_040"),
                t("UI_DECK_INIT_041", message=message),
            )

    def _save_configuration_files(self):
        config = self.config
        if config is None:
            raise RuntimeError(t("UI_DECK_INIT_042"))

        config_directory = Path(__file__).parent.parent / "config"
        files = (
            (
                config_directory / "environment_config.json",
                config.environment,
            ),
            (
                config_directory / "user_customization.json",
                config.user_customization,
            ),
        )
        for target_path, data in files:
            write_json_atomic(target_path, data)


def main():
    app = QApplication(sys.argv)
    install_exception_hooks()
    app.setQuitOnLastWindowClosed(False)
    instance_key = hashlib.sha256(str(project_root).encode("utf-8")).hexdigest()[:12]
    lock_path = Path(tempfile.gettempdir()) / f"nms_dynamic_suit_voice_{instance_key}.lock"
    instance_lock = QLockFile(str(lock_path))
    instance_lock.setStaleLockTime(0)
    if not instance_lock.tryLock(0):
        return
    window = ControlDeckDashboard()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
