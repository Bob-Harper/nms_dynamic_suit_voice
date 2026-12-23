# installer.py
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Protocol, cast

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

LOCALIZATION_DIR = ROOT_DIR / "data" / "localization"


class _ShellLinkW(Protocol):
    def SetPath(self, pszFile: str) -> None: ...
    def SetArguments(self, pszArgs: str) -> None: ...
    def SetWorkingDirectory(self, pszDir: str) -> None: ...
    def SetIconLocation(self, pszIconPath: str, iIcon: int) -> None: ...
    def QueryInterface(self, iid: object) -> "_PersistFile": ...


class _PersistFile(Protocol):
    def Save(self, pszFileName: str, fRemember: bool | int) -> None: ...


class InstallerTranslator:
    def __init__(self, localization_dir: Path, language: str = "en_us"):
        self.localization_dir = localization_dir
        self._fallback = self._load_pack("en_us")
        self.set_language(language)

    def _load_pack(self, language: str) -> dict[str, str]:
        pack_file = self.localization_dir / language / "install.json"
        if not pack_file.is_file():
            return {}
        try:
            data = json.loads(pack_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {
                    k: v for k, v in data.items()
                    if isinstance(v, str) and k not in {"Default0", "BOF", "EOF"}
                }
        except Exception:
            pass
        return {}

    def set_language(self, language: str) -> None:
        lang = (language or "en_us").strip().lower()
        self.language = lang
        if lang == "en_us":
            self._strings = dict(self._fallback)
        else:
            self._strings = {**self._fallback, **self._load_pack(lang)}

    def t(self, key: str, **kwargs) -> str:
        text = self._strings.get(key) or self._fallback.get(key) or key
        if not kwargs:
            return text
        try:
            return text.format(**kwargs)
        except (KeyError, ValueError):
            fallback = self._fallback.get(key)
            if fallback and fallback != text:
                try:
                    return fallback.format(**kwargs)
                except (KeyError, ValueError):
                    pass
            return text


translator = InstallerTranslator(ROOT_DIR / "data" / "localization")
t = translator.t


def discover_locales() -> list[tuple[str, str]]:
    """Returns [(code, display_name), ...] sorted by folder name."""
    found: list[tuple[str, str]] = []
    if LOCALIZATION_DIR.is_dir():
        for entry in sorted(LOCALIZATION_DIR.iterdir()):
            if not entry.is_dir():
                continue
            pack_file = entry / "interface.json"
            if not pack_file.is_file():
                continue

            code = entry.name.lower()
            label = code
            try:
                data = json.loads(pack_file.read_text(encoding="utf-8"))
                raw_name = data.get("locale_display_name")
                if isinstance(raw_name, str) and raw_name.strip():
                    label = raw_name.strip()
            except (OSError, json.JSONDecodeError):
                pass

            found.append((code, label))

    return found or [("en_us", "English (US)")]


def apply_locale(code: str) -> str:
    code = (code or "en_us").strip().lower()
    os.environ["NMS_DSV_LOCALE"] = code
    translator.set_language(code)
    return code


def choose_language(default_code: str = "en_us") -> str:
    locales = discover_locales()

    # If only 1 pack exists, no need to pester them unless you want to
    if len(locales) == 1:
        return apply_locale(locales[0][0])
    # The following is not localized as it takes place before localization
    print(
        "\nSelecting a language here updates ui_locale in user_customization.json"
        "\n(other saved settings are preserved, and ui_locale can be changed later)"
        "\nChoose a language:"
    )
    default_idx = 1
    for idx, (code, label) in enumerate(locales, start=1):
        if code == default_code:
            default_idx = idx
        print(f"  {idx}) {label}")
    while True:
        raw = input(f"[{default_idx}]: ").strip()
        if raw == "":
            return apply_locale(locales[default_idx - 1][0])
        if raw.isdigit():
            num = int(raw)
            if 1 <= num <= len(locales):
                return apply_locale(locales[num - 1][0])
        print(f"Please enter a number from 1 to {len(locales)}.")

AUTOALL = False
# ==============================================================================
# VENV SELF-BOOTSTRAPPER
# If running outside the local venv, automatically restart inside the venv.
# ==============================================================================
venv_python = Path("venv/Scripts/python.exe").absolute()
# Ensure no infinite loop by checking if sys.executable points to this venv
if venv_python.exists() and Path(sys.executable).absolute() != venv_python:
    if "--download-model" not in sys.argv:  # Don't interrupt explicit sub-flags
        print(t("INSTALL_060"))
        # Restart the script using the venv's Python binary, passing along all args
        result = subprocess.run([str(venv_python)] + sys.argv)
        sys.exit(result.returncode)
# ==============================================================================


# -------------------------
# Utility: fail-fast runner
# -------------------------
def run(cmd, desc):
    print(f"\n=== {desc} ===")
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as error:
        print(t("INSTALL_001", desc=desc, error=error))
        sys.exit(1)


# -------------------------
# Prompt: auto vs guided
# -------------------------
def choose_mode():
    global AUTOALL
    print(t("INSTALL_002"))
    while True:
        choice = input(t("INSTALL_003")).strip().lower()
        if choice in ("", "y", "yes"):
            AUTOALL = True
            print(t("INSTALL_004"))
            return
        if choice in ("n", "no"):
            AUTOALL = False
            print(t("INSTALL_005"))
            return
        print(t("INSTALL_006"))


def step(desc, func, status_label=None):
    print(f"\n=== {desc} ===")
    if AUTOALL:
        result = func()
        ok = True if result is None else bool(result)
        if ok and status_label:
            print(t("INSTALL_007", label=status_label))
        return ok

    while True:
        choice = input(t("INSTALL_008")).strip().lower()
        if choice in ("", "y", "yes"):
            result = func()
            ok = True if result is None else bool(result)
            if ok and status_label:
                print(t("INSTALL_007", label=status_label))
            return ok
        if choice in ("n", "no"):
            print(t("INSTALL_009", desc=desc))
            if status_label:
                print(t("INSTALL_010", label=status_label))
            return True
        print(t("INSTALL_006"))


# -------------------------
# Step: Check Python
# -------------------------
def check_python():
    out = subprocess.check_output([sys.executable, "--version"], text=True).strip()
    print(out)

    if not out.startswith("Python 3.11"):
        print(t("INSTALL_011", version=out))
        sys.exit(1)


# -------------------------
# Step: Check Git
# -------------------------
def check_git():
    git_exe = shutil.which("git")
    if not git_exe:
        print(t("INSTALL_012"))
        sys.exit(1)

    out = subprocess.check_output([git_exe, "--version"], text=True).strip()
    print(out)


# -------------------------
# Step: Setup venv
# -------------------------
def setup_venv():
    venv_path = ROOT_DIR / "venv"
    python_exe = sys.executable

    if not venv_path.exists():
        run([python_exe, "-m", "venv", str(venv_path)], t("INSTALL_013"))

    print(t("INSTALL_014"))


# -------------------------
# Step: Install requirements
# -------------------------
def install_reqs():
    print(t("INSTALL_015"))

    current_dir = ROOT_DIR
    python_exe = current_dir / "venv" / "Scripts" / "python.exe"
    requirements_file = current_dir / "requirements.txt"

    if not python_exe.exists():
        print(t("INSTALL_016"))
        sys.exit(1)

    print(t("INSTALL_017"))
    run([str(python_exe), "-m", "pip", "install", "--upgrade", "pip"], t("INSTALL_018"))

    # Install utilities used to create Windows desktop shortcuts.
    print(t("INSTALL_019"))
    run([str(python_exe), "-m", "pip", "install", "winshell", "comtypes"], t("INSTALL_020"))

    run([
        str(python_exe), "-m", "pip", "install",
        "-r", str(requirements_file)
    ], t("INSTALL_022"))

    if sys.platform == "win32":
        postinstall_script = current_dir / "venv" / "Scripts" / "pywin32_postinstall.py"
        if postinstall_script.exists():
            subprocess.run(
                [str(python_exe), str(postinstall_script), "-install", "-silent"],
                cwd=str(current_dir),
                check=False,
            )

    print(t("INSTALL_023"))


# -------------------------
# Step: Validate Configuration
# -------------------------
def validate_configuration_layer(locale_code: str = "en_us", dialogue_generator: str = "procedural"):
    config_dir = ROOT_DIR / "config"
    config_dir.mkdir(parents=True, exist_ok=True)

    user_config_path = config_dir / "user_customization.json"
    default_user_path = config_dir / "default_user_customization.json"

    env_config_path = config_dir / "environment_config.json"
    default_env_path = config_dir / "default_environment_config.json"

    if not user_config_path.exists():
        if default_user_path.exists():
            shutil.copy2(default_user_path, user_config_path)
            print(t("INSTALL_024"))
        else:
            with open(user_config_path, "w", encoding="utf-8") as f:
                json.dump({}, f, indent=4)
            print(t("INSTALL_025"))
    else:
        print(t("INSTALL_026", size=user_config_path.stat().st_size))

    if not env_config_path.exists():
        if default_env_path.exists():
            shutil.copy2(default_env_path, env_config_path)
            print(t("INSTALL_027"))
        else:
            print(t("INSTALL_028", path=default_env_path.resolve()))
            print(t("INSTALL_029", path=env_config_path))
            sys.exit(1)
    else:
        print(t("INSTALL_030", size=env_config_path.stat().st_size))

    for cfg_path in (user_config_path, env_config_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                loaded_data = json.load(f)
        except Exception as e:
            print(t("INSTALL_031"))
            print(f"{cfg_path.resolve()}: {type(e).__name__}: {e}")
            print(t("INSTALL_032", path=cfg_path, error=e))
            sys.exit(1)

        if cfg_path == user_config_path and isinstance(loaded_data, dict):
            chosen_ui = (locale_code or "en_us").strip().lower()

            changed = False
            if loaded_data.get("ui_locale") != chosen_ui:
                loaded_data["ui_locale"] = chosen_ui
                changed = True

            if changed:
                with open(user_config_path, "w", encoding="utf-8") as f:
                    json.dump(loaded_data, f, indent=4, ensure_ascii=False)
                    f.write("\n")


# -------------------------
# Step: Copy Mod Assets (Audio & Global Configs)
# -------------------------
def copy_starter_wems():
    starter = ROOT_DIR / "DYNAMIC_SUIT_VOICE"
    steam = Path("C:/Program Files (x86)/Steam/steamapps/common/No Man's Sky/GAMEDATA/MODS/DYNAMIC_SUIT_VOICE")

    if not starter.exists():
        print(t("INSTALL_041", path=starter))
        return False

    copied = 0
    skipped = 0

    try:
        for src_file in starter.rglob("*"):
            if not src_file.is_file():
                continue
            if src_file.name.lower() == "desktop.ini" or src_file.suffix.lower() == ".tmp":
                continue

            rel_path = src_file.relative_to(starter)
            dest_file = steam / rel_path

            if dest_file.exists():
                skipped += 1
                continue

            dest_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dest_file)
            copied += 1

        print(t("INSTALL_042", copied=copied, skipped=skipped))
        return True
    except Exception as e:
        print(t("INSTALL_043", error=e))
        return False


# -------------------------
# Step: Warmup TTS
# -------------------------
def warmup_tts():
    project_root = ROOT_DIR
    python_exe = project_root / "venv" / "Scripts" / "python.exe"

    if not python_exe.exists():
        python_exe = Path(sys.executable)

    # Force the subprocess execution pass to bypass capture pipes
    print(t("INSTALL_044"))

    subprocess.run(
        [str(python_exe), "-m", "pipeline.warmup_tts"],
        cwd=str(project_root),
        stdout=sys.stdout,
        stderr=sys.stderr,
        check=True
    )


# -------------------------
# Step: Grab GithubAction compiled decoupled wav2wem and ogg encoder
# -------------------------
def automate_audio_compiler_provisioning() -> bool:
    """
    provisions decoupled wav2wem and ogg encoder by pulling
    open-source fork repository directly into the assets directory.
    """
    # Establish root variables relative to this script's execution path
    project_root = ROOT_DIR
    assets_dir = project_root / "assets"
    target_fork_path = assets_dir / "wav2wem"

    # Define the nested execution paths matching the forked asset structure
    expected_exe = target_fork_path / "assets" / "wav2wem.exe"

    # Verification Guard: If the fresh tools are already active locally, skip entirely
    if expected_exe.exists():
        print(t("INSTALL_045"))
        return True

    print("\n")
    print(t("INSTALL_046"))
    print(t("INSTALL_047", path=target_fork_path))
    print("\n")

    # Purge any corrupted folder stubs before pulling from the repository
    if target_fork_path.exists():
        try:
            shutil.rmtree(target_fork_path)
        except Exception as e:
            print(t("INSTALL_048", error=e))

    assets_dir.mkdir(parents=True, exist_ok=True)

    try:
        # This grabs the latest commit snapshot
        repo_url = "https://github.com/Bob-Harper/wav2wem.git"

        subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, str(target_fork_path)],
            check=True,
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW  # Prevents cmd console windows from flashing
        )

        # 3. Post-Clone Validation Check: Ensure the binaries actually materialized on disk
        if expected_exe.exists():
            print(t("INSTALL_049"))
            print(t("INSTALL_050", name=expected_exe.name))
            print(t("INSTALL_050", name=expected_exe.parent / "oggenc2.exe"))
            print(t("INSTALL_050", name=expected_exe.parent / "libFLAC.dll"))
            return True
        else:
            print(t("INSTALL_051"))
            return False

    except FileNotFoundError:
        print(t("INSTALL_052"))
        return False
    except subprocess.CalledProcessError as e:
        err_text = e.stderr.decode("utf-8", errors="ignore") if e.stderr else str(e)
        print(t("INSTALL_053", error=err_text))
        return False


# -------------------------
# Step: Create Desktop Shortcuts
# -------------------------
def create_shortcuts():
    try:
        import site
        site.main()
        import winshell
        import pythoncom
        from win32com.shell import shell  # type: ignore[reportMissingModuleSource]
    except ImportError as e:
        print(t("INSTALL_054", error=e))
        print(t("INSTALL_055", path=ROOT_DIR / "launch_nms_dsv.py"))
        return False

    try:
        desktop = Path(winshell.desktop())
        root_dir = ROOT_DIR
        python_exe = root_dir / "venv" / "Scripts" / "pythonw.exe"
        launcher_script = root_dir / "launch_nms_dsv.py"
        icon_path = root_dir / "assets" / "nms_dsv_256.ico"

        if not python_exe.exists():
            print(t("INSTALL_056", path=python_exe))
            return False

        raw_shortcut = t("desktop_shortcut").strip()
        safe_shortcut = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", raw_shortcut).strip(" .")
        if not safe_shortcut:
            safe_shortcut = "NMS Exosuit Companion"
        if not safe_shortcut.lower().endswith(".lnk"):
            safe_shortcut += ".lnk"

        shortcuts_to_build = [
            {
                "name": safe_shortcut,
                "target": str(python_exe),
                "args": f'"{launcher_script}"',
                "icon": str(icon_path) if icon_path.exists() else "",
            },
        ]

        for item in shortcuts_to_build:
            shortcut_path = desktop / item["name"]
            link = cast(
                _ShellLinkW,
                pythoncom.CoCreateInstance(
                    shell.CLSID_ShellLink,
                    None,
                    pythoncom.CLSCTX_INPROC_SERVER,
                    shell.IID_IShellLinkW,
                ),
            )
            link.SetPath(item["target"])
            link.SetArguments(item["args"])
            link.SetWorkingDirectory(str(root_dir))
            if item["icon"]:
                link.SetIconLocation(item["icon"], 0)
            link.QueryInterface(pythoncom.IID_IPersistFile).Save(str(shortcut_path), 0)

        print(t("INSTALL_057", path=desktop))
        return True

    except Exception as e:
        print(t("INSTALL_058", error_type=type(e).__name__, error=e))
        print(t("INSTALL_059", path=ROOT_DIR / "launch_nms_dsv.py"))
        return False


def _restart_installer_in_venv(mode: str, locale_code: str):
    project_root = ROOT_DIR
    python_exe = project_root / "venv" / "Scripts" / "python.exe"
    if not python_exe.is_file():
        return None
    if Path(sys.executable).resolve() == python_exe.resolve():
        return None

    print(t("INSTALL_060"))
    return subprocess.run(
        [
            str(python_exe),
            str(Path(__file__).resolve()),
            "--resume-after-venv",
            mode,
            "--locale",
            locale_code,
        ],
        cwd=project_root,
    ).returncode


# -------------------------
# Main
# -------------------------
def main():
    global AUTOALL
    args = sys.argv[1:]
    locale_code = "en_us"
    if "--locale" in args:
        i = args.index("--locale")
        if i + 1 < len(args):
            locale_code = args[i + 1].strip().lower()
            del args[i : i + 2]

    resume_mode = (
        args[1]
        if len(args) == 2 and args[0] == "--resume-after-venv"
        else None
    )
    if resume_mode not in (None, "auto", "guided"):
        raise ValueError(t("INSTALL_085", mode=resume_mode))

    if resume_mode is None:
        locale_code = choose_language(locale_code)
        print(t("INSTALL_061"))
        print(t("INSTALL_062", interpreter=sys.executable))
        choose_mode()

        step(t("INSTALL_063"), check_python, t("INSTALL_064"))

        step(t("INSTALL_065"), check_git, t("INSTALL_066"))

        step(t("INSTALL_067"), setup_venv, t("INSTALL_068"))
        handoff_status = _restart_installer_in_venv("auto" if AUTOALL else "guided", locale_code)
        if handoff_status is not None:
            sys.exit(handoff_status)
        print(t("INSTALL_069", interpreter=sys.executable))

    else:
        apply_locale(locale_code)
        AUTOALL = resume_mode == "auto"
        print(t("INSTALL_069", interpreter=sys.executable))
        check_python()

    step(t("INSTALL_070"), install_reqs, t("INSTALL_071"))

    step(
        t("INSTALL_072"),
        lambda: validate_configuration_layer(locale_code),
        t("INSTALL_073"),
    )


    step(t("INSTALL_076"), copy_starter_wems, t("INSTALL_077"))

    step(t("INSTALL_078"), warmup_tts, t("INSTALL_079"))

    if not step(t("INSTALL_080"), automate_audio_compiler_provisioning, t("INSTALL_081")):
        sys.exit(1)
    step(t("INSTALL_082"), create_shortcuts, t("INSTALL_083"))

    print(t("INSTALL_084"))


if __name__ == "__main__":
    main()
