# pipeline/procedural_index.py
"""
The flat views of consolidated.json that the cache code and the UI need.

consolidated.json is nested (sections -> groups -> intents, plus aliases), but the cache build, the top-up
worker and the cache panel all want "a list of wem ids" or "{wem_id: info}". This builds both, from the same
index the generator uses, so the cache can never disagree with the data about which wems exist.
"""
from pipeline.procedural_utils import generate, get_index, load_procedural_data


def all_wem_ids():
    """Every wem the game can play: all intents plus all aliases, as sorted strings.
    Aliases are real audio files the game triggers, so they need cached replacements too."""
    intents, _, aliases = get_index()
    return sorted(set(intents) | set(aliases), key=int)


def build_intent_map():
    """{wem_id: {...}} in the shape the cache panel already reads ("Transcription"),
    plus the extra fields consolidated.json carries. One entry per wem, aliases included."""
    intents, _, aliases = get_index()
    alias_entries = load_procedural_data()["message_generation"].get("aliases", {})

    intent_map = {}
    for wem in all_wem_ids():
        entry = intents.get(wem) or alias_entries.get(wem, {})
        intent_map[wem] = {
            "Filename": entry.get("filename", f"{wem}.wem"),
            "Transcription": entry.get("original_transcription", ""),
            "localization": entry.get("localization", ""),
            "event": entry.get("event", ""),
            "alias_of": entry.get("alias_of", ""),
        }
    return intent_map


def generate_unique(wem_id, count, max_tries=None):
    """Up to `count` DIFFERENT generated lines for one wem (fewer if the pools run out of variety).
    Pure random picks repeat, and a few wems have fewer than 16 possible lines, so caching
    16 independent picks would store duplicates."""
    if max_tries is None:
        max_tries = max(50, count * 25)
    lines = []
    for _ in range(max_tries):
        if len(lines) >= count:
            break
        text = generate(wem_id)
        if text not in lines:
            lines.append(text)
    return lines


def generate_fresh_line(config, wem_id, max_tries=30):
    """One generated line for this wem that is NOT among the recent ones (config.recent_lines_text).
    When a wem runs out of variety, the memory is cleared and a new round starts, so every line is used
    once before any repeats. Call this then replace --name--."""
    wem_id = str(wem_id)
    recent = config.recent_lines_text.setdefault(wem_id, [])

    text = generate(wem_id)
    for _ in range(max_tries):
        if text not in recent:
            break
        text = generate(wem_id)
    else:
        recent.clear()          # variety exhausted: start a new round

    recent.append(text)
    del recent[:-max(1, int(config.quick_cache_max))]   # never remember more than one cache-worth
    return text