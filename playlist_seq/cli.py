"""CLI entry point for playlist-seq."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Optional

import click

from . import __version__
from .cache import FeatureCache
from .features import (
    TrackFeatures,
    apply_manual_overrides,
    clamp_bpm,
    featurize_track_essentia,
    normalize_energy_across_playlist,
    resolve_audio_file,
)
from .musicbrainz import lookup_mbid
from .output import export_json, format_ascii_viz, format_rich_table, format_table
from .sequencer import sequence

logger = logging.getLogger("playlist_seq")


def _load_input(path: Path) -> list[dict]:
    """Load tracks from JSON or CSV input file."""
    suffix = path.suffix.lower()
    if suffix == ".json":
        with open(path) as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise click.BadParameter(f"Expected a JSON array, got {type(data).__name__}")
        return data
    elif suffix == ".csv":
        import csv

        with open(path) as f:
            reader = csv.DictReader(f)
            return list(reader)
    else:
        raise click.BadParameter(f"Unsupported input format: {suffix} (use .json or .csv)")


def _parse_weights(ctx, param, value: str) -> tuple[float, float, float]:
    """Parse comma-separated weights."""
    try:
        parts = [float(x) for x in value.split(",")]
        if len(parts) != 3:
            raise ValueError
        return (parts[0], parts[1], parts[2])
    except ValueError:
        raise click.BadParameter("Weights must be 3 comma-separated floats (e.g., 0.25,0.50,0.25)")


def _parse_arc_targets(ctx, param, value: Optional[str]) -> Optional[list[float]]:
    """Parse comma-separated arc target energy values."""
    if not value:
        return None
    try:
        return [float(x) for x in value.split(",")]
    except ValueError:
        raise click.BadParameter("Arc targets must be comma-separated floats (e.g., 0.8,0.6,0.4)")


@click.command()
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option("--title", required=True, help="Playlist name (used in output header).")
@click.option(
    "--arc",
    default="none",
    type=click.Choice(["none", "wind-down", "build-up", "peak-valley"]),
    help="Energy arc mode.",
)
@click.option(
    "--arc-target",
    default=None,
    callback=_parse_arc_targets,
    help="Custom arc: comma-separated target energy values per position (e.g., 0.8,0.6,0.4,0.2).",
)
@click.option(
    "--arc-strength",
    default=0.5,
    type=float,
    help="Weight of arc target penalty (0-1). Default 0.5.",
)
@click.option(
    "--weights",
    default="0.25,0.50,0.25",
    callback=_parse_weights,
    help="BPM,Energy,Key weights (comma-separated).",
)
@click.option(
    "--optimizer",
    default="greedy",
    type=click.Choice(["greedy", "greedy+2opt"]),
    help="Sequencing algorithm.",
)
@click.option(
    "--audio-dir",
    default=None,
    type=click.Path(exists=True, path_type=Path),
    help="Path to local audio files for Essentia fallback.",
)
@click.option(
    "--spotify",
    default=None,
    help="Spotify playlist URL (overrides input_file for track list).",
)
@click.option(
    "--output",
    "output_path",
    default=None,
    type=click.Path(path_type=Path),
    help="Output file path (.json or .txt). Default: stdout.",
)
@click.option("--viz", is_flag=True, help="Print ASCII energy curve.")
@click.option("--plain", is_flag=True, help="Use plain text output instead of rich formatting.")
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging.")
@click.version_option(version=__version__)
def main(
    input_file: Path,
    title: str,
    arc: str,
    arc_target: Optional[list[float]],
    arc_strength: float,
    weights: tuple[float, float, float],
    optimizer: str,
    audio_dir: Optional[Path],
    spotify: Optional[str],
    output_path: Optional[Path],
    viz: bool,
    plain: bool,
    verbose: bool,
) -> None:
    """Sequence a playlist for optimal audio flow.

    INPUT_FILE is a JSON or CSV file with track metadata.
    """
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.WARNING,
        format="%(levelname)s: %(message)s",
    )

    cache = FeatureCache()

    # --- Load tracks ---
    if spotify:
        from .spotify import fetch_playlist_tracks

        click.echo(f"Fetching tracks from Spotify playlist...", err=True)
        raw_tracks = fetch_playlist_tracks(spotify)
    else:
        raw_tracks = _load_input(input_file)

    if not raw_tracks:
        click.echo("No tracks found in input.", err=True)
        sys.exit(1)

    click.echo(f"Loaded {len(raw_tracks)} tracks.", err=True)

    # --- Build TrackFeatures ---
    tracks: list[TrackFeatures] = []
    for raw in raw_tracks:
        tf = TrackFeatures(
            artist=raw.get("artist", ""),
            title=raw.get("title", ""),
            mbid=raw.get("mbid"),
        )
        # Apply manual overrides from input
        tf = apply_manual_overrides(tf, raw)

        # If still missing features, try Essentia
        if not tf.is_complete and audio_dir:
            audio_file = resolve_audio_file(tf.artist, tf.title, audio_dir)
            if audio_file:
                try:
                    essentia_tf = featurize_track_essentia(audio_file)
                    if tf.bpm is None:
                        tf.bpm = essentia_tf.bpm
                    if tf.energy is None:
                        tf.energy = essentia_tf.energy
                    if tf.key is None:
                        tf.key = essentia_tf.key
                    click.echo(f"  Essentia: {tf.artist} - {tf.title}", err=True)
                except Exception as e:
                    logger.warning(f"Essentia failed for {tf.title}: {e}")

        # Resolve MBID if needed for caching
        if not tf.mbid:
            tf.mbid = lookup_mbid(tf.artist, tf.title, cache)

        if not tf.is_complete:
            missing = []
            if tf.bpm is None:
                missing.append("bpm")
            if tf.energy is None:
                missing.append("energy")
            if tf.key is None:
                missing.append("key")
            click.echo(
                f"  Warning: {tf.artist} - {tf.title} missing: {', '.join(missing)}",
                err=True,
            )

        tracks.append(tf)

    # --- Normalize energy ---
    normalize_energy_across_playlist(tracks)

    # --- Sequence ---
    click.echo(f"Sequencing with {optimizer}...", err=True)
    ordered = sequence(
        tracks,
        weights=weights,
        optimizer=optimizer,
        arc_mode=arc,
        arc_targets=arc_target,
        arc_strength=arc_strength,
    )

    # --- Output ---
    if output_path and output_path.suffix == ".json":
        export_json(ordered, title, arc, optimizer, weights, output_path)
        click.echo(f"Exported to {output_path}", err=True)
    elif output_path:
        table = format_table(ordered, title, arc, optimizer, weights)
        output_path.write_text(table)
        click.echo(f"Written to {output_path}", err=True)
    elif plain:
        table = format_table(ordered, title, arc, optimizer, weights)
        click.echo(table)
    else:
        format_rich_table(ordered, title, arc, optimizer, weights)

    if viz:
        click.echo()
        click.echo(format_ascii_viz(ordered))

    cache.close()


if __name__ == "__main__":
    main()
