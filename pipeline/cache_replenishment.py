# pipeline\cache_replenishment.py
from pathlib import Path
from datetime import datetime
from .procedural_utils import generate
from .tts_utils import run_tts
from .dsv2wem_convert import convert_to_wem


def generate_replacement_voice_line(config, wem_id, output_path: Path):
    """
    Generate a new WEM for either cache or immediate use.
    - output_path: directory where WEM should be saved (cache dir or mod_dir)
    """
    reworded = generate(config, wem_id).replace("--name--", config.player_name)

    temp_wav_path = run_tts(config, reworded, wem_id)

    # Ensure output path exists
    output_path.mkdir(parents=True, exist_ok=True)

    # Determine final WEM filename
    if output_path == config.mod_dir:
        final_wem_path = output_path / f"{wem_id}.wem"
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        final_wem_path = output_path / f"{wem_id}_{timestamp}.wem"

    # Convert WAV to WEM
    convert_to_wem(config, temp_wav_path, output_path=final_wem_path)
    return final_wem_path
