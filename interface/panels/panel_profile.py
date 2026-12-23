# interface/panels/panel_1_profile.py
import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox
)
from pipeline.localization import t, LOCALIZATION_DIR, get_language, set_language


class ProfilePanel(QWidget):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self._build_ui()
        self._initialize_data_fields()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(15, 15, 15, 15)

        card_style = (
            "background-color: #141923; "
            "border: 1px solid #1f2430; "
            "border-radius: 6px;"
        )
        header_style = (
            "color: #ffaa00; "
            "font-weight: bold; "
            "font-family: 'Consolas', monospace; "
            "border: none;"
        )
        sublabel_style = (
            "color: #5c6773; "
            "font-size: 11px; "
            "border: none;"
        )
        combo_style = (
            "background-color: #0c0c0e; "
            "border: 1px solid #1f2430; "
            "border-radius: 4px; "
            "padding: 6px; "
            "color: #ffffff;"
        )

        # --- TOP ROW: 2-Column Split (Identity Left | UI Language Right) ---
        top_row_layout = QHBoxLayout()
        top_row_layout.setSpacing(15)

        # Left Card: Iteration Identity Designation
        identity_group = QWidget()
        identity_group.setStyleSheet(card_style)
        id_layout = QVBoxLayout(identity_group)
        id_layout.setContentsMargins(15, 15, 15, 15)

        id_header = QLabel(t("UI_PANEL_PROFILE_001"))
        id_header.setStyleSheet(header_style)

        id_label = QLabel(t("UI_PANEL_PROFILE_002"))
        id_label.setStyleSheet(sublabel_style)

        self.name_entry = QLineEdit()
        self.name_entry.setPlaceholderText(t("UI_PANEL_PROFILE_003"))
        self.name_entry.setStyleSheet(
            "QLineEdit {"
            " background-color: #0c0c0e;"
            " border: 1px solid #1f2430;"
            " border-radius: 4px;"
            " padding: 6px;"
            " color: #ffffff;"
            " font-family: 'Consolas', monospace;"
            "}"
            "QLineEdit:focus { border: 1px solid #ffaa00; }"
        )
        self.name_entry.textChanged.connect(self._on_iteration_name_changed)

        id_layout.addWidget(id_header)
        id_layout.addWidget(id_label)
        id_layout.addWidget(self.name_entry)
        id_layout.addStretch()

        # Right Card: Control Deck Interface Language
        ui_locale_group = QWidget()
        ui_locale_group.setStyleSheet(card_style)
        ui_locale_layout = QVBoxLayout(ui_locale_group)
        ui_locale_layout.setContentsMargins(15, 15, 15, 15)

        ui_locale_header = QLabel(t("UI_PANEL_PROFILE_004"))
        ui_locale_header.setStyleSheet(header_style)

        ui_locale_label = QLabel(t("UI_PANEL_PROFILE_005"))
        ui_locale_label.setStyleSheet(sublabel_style)

        self.ui_locale_combo = QComboBox()
        self.ui_locale_combo.setStyleSheet(combo_style)
        self._populate_ui_locales()

        ui_locale_note = QLabel(t("UI_PANEL_PROFILE_006"))
        ui_locale_note.setStyleSheet(
            "color: #5c6773; font-size: 10px; font-style: italic; border: none;"
        )

        ui_locale_layout.addWidget(ui_locale_header)
        ui_locale_layout.addWidget(ui_locale_label)
        ui_locale_layout.addWidget(self.ui_locale_combo)
        ui_locale_layout.addWidget(ui_locale_note)
        ui_locale_layout.addStretch()

        top_row_layout.addWidget(identity_group, stretch=1)
        top_row_layout.addWidget(ui_locale_group, stretch=1)
        layout.addLayout(top_row_layout)

        # --- MIDDLE CARD: Exosuit Core System Briefing ---
        briefing_group = QWidget()
        briefing_group.setStyleSheet(card_style)
        brief_layout = QVBoxLayout(briefing_group)
        brief_layout.setContentsMargins(15, 15, 15, 15)
        brief_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        brief_header = QLabel(t("UI_PANEL_PROFILE_007"))
        brief_header.setStyleSheet(header_style)

        self.welcome_label = QLabel()
        self.welcome_label.setWordWrap(True)
        self.welcome_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.welcome_label.setStyleSheet(
            "color: #ffffff; font-size: 13px; font-family: 'Segoe UI', sans-serif; border: none;"
        )

        brief_layout.addWidget(brief_header)
        brief_layout.addWidget(self.welcome_label)
        brief_layout.addStretch()
        layout.addWidget(briefing_group, stretch=1)

    def _populate_ui_locales(self):
        """Scans data/localization/ for installed locale folders and populates the dropdown."""
        self.ui_locale_combo.clear()
        discovered: list[tuple[str, str]] = []

        if LOCALIZATION_DIR.is_dir():
            for entry in sorted(LOCALIZATION_DIR.iterdir()):
                if not entry.is_dir():
                    continue
                interface_file = entry / "interface.json"
                if not interface_file.is_file():
                    continue

                code = entry.name.lower()
                display_name = ""
                try:
                    data = json.loads(interface_file.read_text(encoding="utf-8"))
                    raw_name = data.get("locale_display_name")
                    if isinstance(raw_name, str):
                        display_name = raw_name.strip()
                except (OSError, json.JSONDecodeError):
                    pass

                discovered.append((code, display_name))

        if not discovered:
            discovered = [("en_us", "")]

        for code, display_name in discovered:
            friendly = display_name if display_name else code
            label = f"{friendly} [{code}]" if friendly != code else code
            self.ui_locale_combo.addItem(label, code)
        active_code = get_language()
        if self.config and hasattr(self.config, "customization"):
            active_code = (
                self.config.customization.get("ui_locale")
                or active_code
            ).strip().lower()

        idx = self.ui_locale_combo.findData(active_code)
        if idx != -1:
            self.ui_locale_combo.setCurrentIndex(idx)

    def _initialize_data_fields(self):
        """Loads configuration fields from the configuration instance."""
        if not self.config:
            return

        self.name_entry.setText(self.config.player_name)

        ui_locale = (
            self.config.customization.get("ui_locale")
            or get_language()
        ).strip().lower()
        locale_idx = self.ui_locale_combo.findData(ui_locale)
        if locale_idx != -1:
            self.ui_locale_combo.setCurrentIndex(locale_idx)

    def _on_iteration_name_changed(self, text):
        self._refresh_briefing_text_layout()

    def _refresh_briefing_text_layout(self):
        current_name = self.name_entry.text().strip()
        if not current_name:
            current_name = "..."

        welcome_text = t(
            "UI_PANEL_PROFILE_014",
            name=current_name,
            engage_btn=t("UI_DECK_INIT_009"),
        )
        self.welcome_label.setText(welcome_text)



    def gather_settings(self):
        if not self.config:
            return

        self.config.user_customization["player_name"] = self.name_entry.text().strip()

        selected_ui_locale = self.ui_locale_combo.currentData() or "en_us"
        self.config.user_customization["ui_locale"] = selected_ui_locale
        set_language(selected_ui_locale)

        if "phrase_settings" not in self.config.user_customization:
            self.config.user_customization["phrase_settings"] = {}
