# cache_topup_to_max.py
from .config import SuitVoiceConfig
from .procedural_utils import all_wem_ids
from .quick_cache import QuickCacheEngine

config = SuitVoiceConfig()
qce = QuickCacheEngine(config)

wem_ids_raw = all_wem_ids(config)          # kept under the old name in case anything else imports it


def fill_cache_for_ids(wem_ids=None, max_count=None):
    """Queue enough replacement jobs that every wem has max_count cached variations. Returns jobs queued."""
    if wem_ids is None:
        wem_ids = all_wem_ids(config)
    if max_count is None:
        max_count = config.quick_cache_max

    queued = 0
    for wem_id in map(str, wem_ids):
        wem_dir = config.quick_cache_dir / wem_id
        wem_dir.mkdir(parents=True, exist_ok=True)

        missing = max_count - len(list(wem_dir.glob("*.wem")))
        for _ in range(max(0, missing)):
            qce.enqueue_job(qce._replacement_wrapper, wem_id, wem_dir)
            queued += 1
    return queued


if __name__ == "__main__":
    fill_cache_for_ids(wem_ids_raw)
