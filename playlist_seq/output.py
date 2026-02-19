"""Output formatting: table, JSON export, and ASCII energy visualization."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .features import TrackFeatures
from .sequencer import transition_cost


def format_table(
    tracks: list[TrackFeatures],
    title: str,
    arc_mode: str,
    optimizer: str,
    weights: tuple[float, float, float],
) -> str:
    """Format the sequenced tracklist as an aligned text table."""
    total_cost = 0.0
    trans_scores: list[Optional[float]] = [None]
    for i in range(1, len(tracks)):
        c = transition_cost(tracks[i - 1], tracks[i], weights)
        trans_scores.append(c)
        total_cost += c

    lines = [
        f"Playlist: {title}",
        f"Arc: {arc_mode} | Optimizer: {optimizer} | Total cost: {total_cost:.2f}",
        "",
    ]

    # Header
    header = f"{'#':>3}  {'Title':<40}  {'BPM':>5}  {'Energy':>6}  {'Key':>4}  {'Trans.':>6}"
    lines.append(header)
    lines.append("-" * len(header))

    for i, t in enumerate(tracks):
        num = str(i + 1)
        display_title = f"{t.artist} - {t.title}" if t.artist else t.title
        if len(display_title) > 38:
            display_title = display_title[:35] + "..."
        bpm_str = f"{t.bpm:.0f}" if t.bpm is not None else "?"
        energy_str = f"{t.energy:.2f}" if t.energy is not None else "?"
        key_str = t.key or "?"
        trans_str = f"{trans_scores[i]:.2f}" if trans_scores[i] is not None else "--"

        lines.append(
            f"{num:>3}  {display_title:<40}  {bpm_str:>5}  {energy_str:>6}  {key_str:>4}  {trans_str:>6}"
        )

    return "\n".join(lines)


def format_ascii_viz(tracks: list[TrackFeatures], width: int = 60) -> str:
    """Render an ASCII energy curve."""
    if not tracks:
        return ""

    rows = 10  # vertical resolution
    lines = []
    energies = [t.energy or 0.0 for t in tracks]
    n = len(energies)

    for row in range(rows, -1, -1):
        threshold = row / rows
        label = f"{threshold:.1f}" if row % 2 == 0 else "   "
        cells = []
        for e in energies:
            if abs(e - threshold) < (0.5 / rows):
                cells.append("*")
            else:
                cells.append(" ")
        line = f"  {label:>4} | {'  '.join(cells)}"
        lines.append(line)

    # X-axis
    axis = "       +" + "--+--" * n
    lines.append(axis)
    nums = "        " + "  ".join(f"{i+1:<3}" for i in range(n))
    lines.append(nums)

    return "\n".join(["Energy"] + lines)


def export_json(
    tracks: list[TrackFeatures],
    title: str,
    arc_mode: str,
    optimizer: str,
    weights: tuple[float, float, float],
    output_path: Path,
) -> None:
    """Export sequenced playlist as JSON."""
    total_cost = 0.0
    trans_scores: list[Optional[float]] = [None]
    for i in range(1, len(tracks)):
        c = transition_cost(tracks[i - 1], tracks[i], weights)
        trans_scores.append(c)
        total_cost += c

    data = {
        "playlist": title,
        "arc": arc_mode,
        "optimizer": optimizer,
        "weights": {"bpm": weights[0], "energy": weights[1], "key": weights[2]},
        "total_cost": round(total_cost, 4),
        "tracks": [
            {
                "position": i + 1,
                "artist": t.artist,
                "title": t.title,
                "bpm": round(t.bpm, 1) if t.bpm else None,
                "energy": round(t.energy, 4) if t.energy else None,
                "key": t.key,
                "transition_cost": round(trans_scores[i], 4) if trans_scores[i] else None,
            }
            for i, t in enumerate(tracks)
        ],
    }
    output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
