# config.py
import json
import sys
from pathlib import Path
from .debug_support import record_exception


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)

# Merge defaults with custom user values to ensure any new keys are added.
# say it with me: never overwrite existing user customized configuration
def deep_merge(base: dict, override: dict) -> dict:
    result = base.copy()
    for key, value in override.items():
        if (
            key in result
            and isinstance(result[key], dict)
            and isinstance(value, dict)
        ):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result

class SuitVoiceConfig:
    def __init__(self):
        # Anchor to project root (parent of pipeline/)
        root_dir = Path(__file__).parent.parent
        config_dir = root_dir / "config"

        self.project_root = root_dir
        # Load file structures
        self.default_environment = load_json(config_dir / "default_environment_config.json")
        self.environment = load_json(config_dir / "environment_config.json")
        self.default_customization = load_json(config_dir / "default_customization.json")
        self.user_customization = load_json(config_dir / "user_customization.json")
        self.panel_customization = load_json(config_dir / "panel_layout.json")

        self.user_customization_file = config_dir / "user_customization.json"

        # --- PROJECT METADATA ---
        project_meta = self.environment.get("project", {})
        v_num = project_meta.get("version", "Something")
        v_major = project_meta.get("release_major", "Went")
        v_minor = project_meta.get("release_minor", "Wrong")
        self.project_url = project_meta.get("base_url")
        support_path = project_meta.get("support")
        # join the base repository link with the support subdirectory target
        self.support_url = f"{self.project_url.rstrip('/')}/{support_path}"
        # Compiles to schema example: "v1.2.2 (Unchained.QT)"
        self.version_signature = f"v{v_num} ({v_major}.{v_minor})"

        # Repeat after me: never overwrite existing user customized configuration
        effective_user_customization = {
            **self.user_customization
        }

        self.customization = deep_merge(
            self.default_customization,
            effective_user_customization,
        )

        # --- RUNTIME SETTINGS ---
        runtime = self.environment.get("runtime", {})
        self.check_interval = float(runtime.get("check_interval"))
        self.max_session_lines = int(runtime.get("max_session_lines"))
        self.quick_cache_max = int(runtime.get("quick_cache_max"))

        # ====================================================
        # CORE FILESYSTEM PATHS (From environment_config.json -> "paths")
        # ====================================================
        paths = self.environment.get("paths", {})

        # Game Mod Directory (Must exist to track file updates)
        self.mod_dir = self.resolve_json_path(paths.get("mod_dir"), root_dir, must_exist=True)

        # System tray icon path used by the Qt control deck
        icon_path_obj = self.resolve_json_path(paths.get("icon_image"), root_dir, must_exist=True)
        self.icon_image = str(icon_path_obj)

        # Engine Cache Locations (Will be auto-provisioned below)
        self.temp_wem_dir = self.resolve_json_path(paths.get("temp_wem_dir"), root_dir, must_exist=False)
        self.temp_wav_dir = self.resolve_json_path(paths.get("temp_wav_dir"), root_dir, must_exist=False)
        self.quick_cache_dir = self.resolve_json_path(paths.get("quick_cache_dir"), root_dir, must_exist=False)

        # Logging for Debug interface
        self.debug_reports_path = self.resolve_json_path(
            paths.get("debug_reports_label"),
            root_dir,
            must_exist=False
        )

        # Window platform subprocess flags
        self.create_no_window = 0x08000000 if sys.platform == "win32" else 0

        # Enforce workspace directories (all paths are strict non-nullable Path types to placate pylance)
        for d in [self.temp_wem_dir, self.temp_wav_dir, self.quick_cache_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # --- PROMPT ASSETS & FILES ---

        self.procedural_data = load_json(self.resolve_json_path(
            paths.get("procedural_data"),
            root_dir,
            must_exist=True,
        ))
        self.procedural_index = None
        self.procedural_prefs = self.customization.get("procedural_prefs", {})

        # --- USER PROFILE & CUSTOMIZATION ---
        self.player_name = self.customization.get("player_name")

        locale = (getattr(self, "ui_locale", None) or "en_us").strip().lower()

        self.voice_effects = self.customization.get("voice_effects", {})

        # ====================================================
        # EXTERNAL TOOLS INFRASTRUCTURE
        # ====================================================
        external_tools = self.environment.get("external_tools", {})

        # Resolve the unified assets installation directory folder path
        self.wav2wem_assets_dir = self.resolve_json_path(
            external_tools.get("wav2wem_assets_path"),
            root_dir,
            must_exist=True
        )
        self.w2wexe = external_tools.get("wav2wem_assets_w2wexe")
        self.oggenc2 = external_tools.get("wav2wem_assets_oggenc")

        # Build absolute system tracks for all associated tool binaries
        self.wav2wem_binary_path = self.wav2wem_assets_dir / self.w2wexe # XXX
        self.ogg_encoder_path = self.wav2wem_assets_dir / self.oggenc2

        # --- DATA CATALOGS ---
        data_dir = root_dir / "data"
        self.ttm_model_data = load_json(data_dir / "tts_models.json")
        self.ttm_voices_data = load_json(data_dir / "tts_voices.json")

        # --- TTS PATH & MODEL RESOLUTION ---
        raw_tts_dir = paths.get("tts_base_dir")
        if not raw_tts_dir:
            raise ValueError("DEBUG TOKEN = TTSDIR_SIG >> tts_base_dir missing in environment_config.json.")
        self.tts_base_dir = root_dir / Path(raw_tts_dir.strip('"'))

        self.tts_model_name = self.customization.get("tts_model")
        if not self.tts_model_name:
            raise ValueError("DEBUG TOKEN = TTSMODEL_SIG >> tts_model missing in user_customization.json.")

        self.tts_voice_bin_name = self.customization.get("tts_voice_bin")
        if not self.tts_voice_bin_name:
            raise ValueError("DEBUG TOKEN = TTSBIN_SIG >> tts_voice_bin missing in user_customization.json.")

        # Resolved file paths for ONNX runtime and downloaders
        self.tts_model = self.tts_base_dir / self.tts_model_name
        self.tts_voice_bin = self.tts_base_dir / self.tts_voice_bin_name

        # Network base URL for tts downloads
        model_url = self.environment.get("model_url", {})
        self.tts_base_url = model_url.get("tts_base_url")

        self.recent_lines_text = {}  # Runtime session state cache tracker: {wem_id_str: [line1, line2, ...]}
        # See about repurposing this into precedural to force regeneration of repeats.

    def resolve_json_path(self, path_str: str, root: Path, must_exist=True) -> Path:
        if not path_str:
            raise ValueError("DEBUG TOKEN = JSONCNFIG_NR >> Required configuration path entry is missing in JSON targets.")

        p = Path(path_str.strip('"'))
        if not p.is_absolute():
            p = root / p

        if must_exist and not p.exists():
            raise FileNotFoundError(f"DEBUG TOKEN = JSONCONFG_NP >> Configuration file element targets a missing path reference: {p}")
        return p

    @staticmethod
    def get_version_signature() -> str:
        """
        Globally accessible static hook. Allows the UI launcher, README tools,
        or update checkers to grab the single source of truth version.
        """
        try:
            config_dir = Path(__file__).parent.parent / "config"
            with open(config_dir / "environment_config.json", "r", encoding="utf-8") as f:
                env = json.load(f)
            meta = env.get("project", {})
            return f"v{meta.get('version')} ({meta.get('release_major')}.{meta.get('release_minor')})"
        except Exception as error:
            token = record_exception(error, "Reading the configured application version")
            return f"Configuration version could not be read. DEBUG TOKEN = {token}"