"""Feature extraction via Essentia and manual overrides."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .camelot import key_string_to_camelot

logger = logging.getLogger(__name__)


@dataclass
class TrackFeatures:
    """Audio features for a single track."""

    artist: str
    title: str
    mbid: Optional[str] = None
    bpm: Optional[float] = None
    energy: Optional[float] = None
    key: Optional[str] = None  # Camelot code, e.g. "8B"

    @property
    def is_complete(self) -> bool:
        return all(v is not None for v in (self.bpm, self.energy, self.key))


def clamp_bpm(bpm: float) -> float:
    """Clamp BPM to [40, 220] range."""
    return max(40.0, min(220.0, bpm))


def compute_energy_composite(
    loudness: float, spectral_centroid: float, onset_rate: float
) -> float:
    """Weighted composite energy (raw, not yet normalized)."""
    return 0.5 * loudness + 0.3 * spectral_centroid + 0.2 * onset_rate


def normalize_energy_across_playlist(tracks: list[TrackFeatures]) -> None:
    """Min-max normalize energy values across the playlist in-place."""
    energies = [t.energy for t in tracks if t.energy is not None]
    if len(energies) < 2:
        return
    lo, hi = min(energies), max(energies)
    if hi - lo < 1e-9:
        for t in tracks:
            if t.energy is not None:
                t.energy = 0.5
        return
    for t in tracks:
        if t.energy is not None:
            t.energy = (t.energy - lo) / (hi - lo)


def extract_features_essentia(audio_path: Path) -> dict:
    """Extract BPM, key, and energy components using Essentia.

    Returns a dict with keys: bpm, key_key, key_scale,
    average_loudness, spectral_centroid_mean, onset_rate.
    Raises ImportError if essentia is not installed.
    """
    try:
        import essentia.standard as es
    except ImportError:
        raise ImportError(
            "Essentia is not installed. Install with: pip install essentia"
        )

    features, _ = es.MusicExtractor(
        lowlevelStats=["mean"],
        rhythmStats=["mean"],
        tonalStats=["mean"],
    )(str(audio_path))

    return {
        "bpm": features["rhythm.bpm"],
        "key_key": features["tonal.key_edma.key"],
        "key_scale": features["tonal.key_edma.scale"],
        "average_loudness": features["lowlevel.average_loudness"],
        "spectral_centroid_mean": features["lowlevel.spectral_centroid.mean"],
        "onset_rate": features["rhythm.onset_rate"],
    }


def featurize_track_essentia(audio_path: Path) -> TrackFeatures:
    """Build a TrackFeatures from a local audio file via Essentia."""
    raw = extract_features_essentia(audio_path)
    camelot = key_string_to_camelot(raw["key_key"], raw["key_scale"])
    energy_raw = compute_energy_composite(
        raw["average_loudness"],
        raw["spectral_centroid_mean"],
        raw["onset_rate"],
    )
    return TrackFeatures(
        artist="",
        title=audio_path.stem,
        bpm=clamp_bpm(raw["bpm"]),
        energy=energy_raw,  # will be normalized later
        key=camelot,
    )


def resolve_audio_file(
    artist: str, title: str, audio_dir: Path
) -> Optional[Path]:
    """Find an audio file matching artist/title via fuzzy matching."""
    try:
        from thefuzz import fuzz
    except ImportError:
        logger.warning("thefuzz not installed, using exact matching only")
        fuzz = None

    target = f"{artist} - {title}".lower()
    audio_exts = {".mp3", ".flac", ".wav", ".ogg", ".m4a", ".aac"}
    best_path: Optional[Path] = None
    best_score = 0

    for f in audio_dir.iterdir():
        if f.suffix.lower() not in audio_exts:
            continue
        candidate = f.stem.lower()
        if fuzz:
            score = fuzz.ratio(target, candidate)
        else:
            score = 100 if target == candidate else 0
        if score > best_score:
            best_score = score
            best_path = f

    if best_score >= 70 and best_path:
        return best_path
    return None


def apply_manual_overrides(
    track: TrackFeatures, raw: dict
) -> TrackFeatures:
    """Apply any non-null manual values from input data."""
    if raw.get("bpm") is not None:
        track.bpm = clamp_bpm(float(raw["bpm"]))
    if raw.get("energy") is not None:
        track.energy = float(raw["energy"])
    if raw.get("key") is not None:
        track.key = str(raw["key"]).upper()
    return track
