"""Camelot wheel mapping and mode-aware key distance."""

# Standard musical key -> Camelot code mapping
KEY_TO_CAMELOT: dict[str, str] = {
    # Major keys (B mode)
    "B major": "1B",   "F# major": "2B",  "Db major": "3B",  "Ab major": "4B",
    "Eb major": "5B",  "Bb major": "6B",  "F major": "7B",   "C major": "8B",
    "G major": "9B",   "D major": "10B",  "A major": "11B",  "E major": "12B",
    # Enharmonic aliases
    "Gb major": "2B",  "C# major": "3B",  "G# major": "4B",
    "D# major": "5B",  "A# major": "6B",
    # Minor keys (A mode)
    "Ab minor": "1A",  "Eb minor": "2A",  "Bb minor": "3A",  "F minor": "4A",
    "C minor": "5A",   "G minor": "6A",   "D minor": "7A",   "A minor": "8A",
    "E minor": "9A",   "B minor": "10A",  "F# minor": "11A", "Db minor": "12A",
    # Enharmonic aliases
    "G# minor": "1A",  "D# minor": "2A",  "A# minor": "3A",
    "C# minor": "12A",
}

CAMELOT_TO_KEY: dict[str, str] = {}
for _k, _v in KEY_TO_CAMELOT.items():
    if _v not in CAMELOT_TO_KEY:
        CAMELOT_TO_KEY[_v] = _k


def parse_camelot(code: str) -> tuple[int, str]:
    """Parse a Camelot code like '8B' into (number, mode)."""
    code = code.strip().upper()
    mode = code[-1]
    number = int(code[:-1])
    if mode not in ("A", "B") or not (1 <= number <= 12):
        raise ValueError(f"Invalid Camelot code: {code}")
    return number, mode


def camelot_distance(code_a: str, code_b: str, cross_mode_penalty: float = 1.5) -> float:
    """Compute mode-aware distance on the Camelot wheel.

    Same-mode distance: min steps around the 12-position circle (0-6).
    Cross-mode at same number: base distance 1.
    Cross-mode at different numbers: circular distance + 1, scaled by penalty.

    Returns a value normalized to [0, 1] (max raw distance ~7 -> 1.0).
    """
    num_a, mode_a = parse_camelot(code_a)
    num_b, mode_b = parse_camelot(code_b)

    # Circular distance on the 12-position wheel
    diff = abs(num_a - num_b)
    circle_dist = min(diff, 12 - diff)

    if mode_a == mode_b:
        raw = circle_dist
    else:
        # Cross-mode: same number = 1 step, different number = circle + 1
        raw = (circle_dist + 1) * cross_mode_penalty

    # Normalize: max possible raw is about 7 * 1.5 = 10.5
    # but practically the max same-mode is 6, max cross-mode is (6+1)*1.5 = 10.5
    max_dist = 7 * cross_mode_penalty
    return min(raw / max_dist, 1.0)


def key_string_to_camelot(key: str, scale: str) -> str:
    """Convert a key string (e.g., 'C', 'major') to Camelot code."""
    lookup = f"{key} {scale}".strip()
    result = KEY_TO_CAMELOT.get(lookup)
    if result is None:
        raise ValueError(f"Unknown key: {lookup}")
    return result
