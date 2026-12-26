# pipeline\procedural_utils.py
import re
import json
import random
from pathlib import Path


# ---------------------------------------------------------------- indexing

def _collect_intents(obj, out):
    for key, value in obj.items():
        if not isinstance(value, dict):
            continue
        if "filename" in value:
            out[key] = value
        else:
            _collect_intents(value, out)


def _collect_blocks(obj, out, groups, parent=None):
    for key, value in obj.items():
        if not isinstance(value, dict):
            continue
        if isinstance(value.get("subject"), list):
            out[key] = value
            groups[key] = parent
        else:
            _collect_blocks(value, out, groups, key)


def _build_index(config):
    """Build the index once and cache it on config."""

    if config.procedural_index is not None:
        return config.procedural_index

    data = config.procedural_data

    intents = {}
    _collect_intents(data["message_intent"], intents)

    generation = {
        k: v for k, v in data["message_generation"].items()
        if k != "aliases"
    }

    blocks, groups = {}, {}
    _collect_blocks(generation, blocks, groups)

    aliases = {
        wem: entry["alias_of"]
        for wem, entry in data["message_generation"].get("aliases", {}).items()
    }

    config.procedural_index = (intents, blocks, aliases, groups)

    return config.procedural_index



def get_index(config):
    """{wem_id: intent}, {block_key: block}, {alias_wem: canonical_wem}."""
    intents, blocks, aliases, _ = _build_index(config)
    return intents, blocks, aliases


def block_group(config, key):
    return _build_index(config)[3].get(key)


def resolve_wem(config, wem_id):
    """Follow alias_of links (message_generation.aliases and intent stubs) to the canonical wem."""
    intents, _, aliases = get_index(config)
    wem_id = str(wem_id)

    for _ in range(5):  # guard against alias loops
        target = aliases.get(wem_id) or intents.get(wem_id, {}).get("alias_of")
        if not target or target == wem_id:
            break
        wem_id = target
    return wem_id


# ----------------------------------------------------------------- helpers

def pick_field(block, field):
    values = block.get(field)
    if not values:
        return None
    return random.choice(values)


def _subjects(config, *keys):
    _, blocks, _ = get_index(config)
    pool = []
    for key in keys:
        if key not in blocks:
            continue
        for s in blocks[key]["subject"]:
            if s not in pool:
                pool.append(s)
    return pool


def _clean(text):
    text = re.sub(r"\s+([.!?])", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


# ------------------------------------------------------- block & address builders

def build_from_block(config, block, intent):
    """Key order in the JSON IS the grammar order. Blank fragments drop out."""
    parts = []

    for key in block:
        if key not in config.procedural_prefs["spoken_keys"]:
            continue

        if key == "append":
            default = config.procedural_prefs["default_append_chance"]
            chance = _probability(intent, "append_chance", default)
            if random.random() >= chance:
                continue
            parts.append(".")

        choice = pick_field(block, key)

        if choice:
            parts.append(choice)

    return _clean(" ".join(parts))

def _probability(intent, key, default):
    raw = intent.get(key, default)
    try:
        pct = float(raw)
    except (TypeError, ValueError):
        pct = default
    return max(0.0, min(100.0, pct)) / 100.0


def pick_address(config, intent):
    chance = _probability(
        intent,
        "address_chance",
        config.procedural_prefs["default_address_chance"]
    )

    mode = intent.get("address_style", "any")
    if mode == "none":
        return ""

    parts = []

    formal = _subjects(config, "address_formal")
    informal = _subjects(config, "address_informal")
    if random.random() < config.procedural_prefs["default_title_chance"] / 100:
        pool = informal if mode == "address_informal" else formal + informal
        if pool:
            parts.append(random.choice(pool))

    return " ".join(parts)


def _assemble(address, body):
    parts = [p for p in (address, body) if p]
    parts = _clean(" ".join(parts))
    return parts if parts.endswith((".", "!", "?")) else parts + "."


# -------------------------------------------------------------- generation parts.append(".")

def capitalize_sentences(text: str) -> str:
    return re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text)


def _generate(config, wem_id):
    """Returns (text, source). source: 'block:<key>' or 'fallback:<reason>'."""
    intents, blocks, _ = get_index(config)

    canonical = resolve_wem(config, wem_id)
    intent = intents.get(canonical)

    if not intent:
        raise ValueError(f"Unknown WEM {wem_id}")

    key = intent.get("generator")

    if not key:
        return intent["original_transcription"], "fallback:no generator"

    block = blocks.get(key)

    if block is None:
        raise ValueError(f"WEM {canonical}: generator '{key}' is not a block in message_generation")

    body = build_from_block(config, block, intent)

    return _assemble(pick_address(config, intent), body), f"block:{key}"


def generate(config, wem_id):
    """wem id in, string out. Unfinished intents return the game's own line, never an error."""
    text, _ = _generate(config, wem_id)
    return capitalize_sentences(text)  # sentence case for the TTS, same as the old picker

def resolve_bulk_aliases(config, wem_list):
    """Follow alias_of links (message_generation.aliases and intent stubs) to the canonical wem."""
    intents, _, aliases = get_index(config)
    canonical_ids = []

    for wem_id in wem_list:
        wem_id = str(wem_id)
        for _ in range(5):  # guard against alias loops
            target = aliases.get(wem_id) or intents.get(wem_id, {}).get("alias_of")
            if not target or target == wem_id:
                break
            wem_id = target
        canonical_ids.append(wem_id)
    return canonical_ids

def all_wem_ids(config):
    """Every wem the game can play: all intents plus all aliases, as sorted strings.
    Aliases are real audio files the game triggers, so they need cached replacements too."""
    intents, _, aliases = get_index(config)
    return sorted(set(intents) | set(aliases), key=int)
