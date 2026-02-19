"""Output formatting: rich table, plain table, JSON export, and ASCII energy viz."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

from .features import TrackFeatures
from .sequencer import transition_cost


def _compute_transitions(
    tracks: list[TrackFeatures], weights: tuple[float, float, float]
) -> tuple[list[Optional[float]], float]:
    """Compute per-transition costs and total cost."""
    total = 0.0
    scores: list[Optional[float]] = [None]
    for i in range(1, len(tracks)):
        c = transition_cost(tracks[i - 1], tracks[i], weights)
        scores.append(c)
        total += c
    return scores, total


def _transition_color(cost: float) -> str:
    """Return a rich color name based on transition cost magnitude."""
    if cost < 0.15:
        return "green"
    elif cost < 0.30:
        return "yellow"
    else:
        return "red"


def _energy_bar(energy: float, width: int = 12) -> str:
    """Render a small inline bar for energy level."""
    filled = int(energy * width)
    return "\u2588" * filled + "\u2591" * (width - filled)


def format_rich_table(
    tracks: list[TrackFeatures],
    title: str,
    arc_mode: str,
    optimizer: str,
    weights: tuple[float, float, float],
) -> None:
    """Print the sequenced tracklist using rich formatting to stderr."""
    from rich.console import Console
    from rich.table import Table
    from rich.text import Text

    trans_scores, total_cost = _compute_transitions(tracks, weights)
    console = Console(stderr=True)

    # Header
    console.print()
    console.print(f"[bold]{title}[/bold]")
    console.print(
        f"[dim]Arc: {arc_mode} | Optimizer: {optimizer} | "
        f"Total cost: {total_cost:.2f}[/dim]"
    )
    console.print()

    table = Table(show_header=True, header_style="bold", box=None, pad_edge=False)
    table.add_column("#", justify="right", style="dim", width=4)
    table.add_column("Title", min_width=30, max_width=45)
    table.add_column("BPM", justify="right", width=5)
    table.add_column("Energy", justify="left", width=16)
    table.add_column("Key", justify="center", width=4)
    table.add_column("Trans.", justify="right", width=6)

    for i, t in enumerate(tracks):
        display_title = f"{t.artist} - {t.title}" if t.artist else t.title
        if len(display_title) > 43:
            display_title = display_title[:40] + "..."

        bpm_str = f"{t.bpm:.0f}" if t.bpm is not None else "?"
        energy_val = t.energy if t.energy is not None else 0.0
        energy_str = f"{_energy_bar(energy_val)} {energy_val:.2f}"
        key_str = t.key or "?"

        if trans_scores[i] is not None:
            color = _transition_color(trans_scores[i])
            trans_text = Text(f"{trans_scores[i]:.2f}", style=color)
        else:
            trans_text = Text("--", style="dim")

        table.add_row(str(i + 1), display_title, bpm_str, energy_str, key_str, trans_text)

    console.print(table)
    console.print()


def format_table(
    tracks: list[TrackFeatures],
    title: str,
    arc_mode: str,
    optimizer: str,
    weights: tuple[float, float, float],
) -> str:
    """Format the sequenced tracklist as a plain text table."""
    trans_scores, total_cost = _compute_transitions(tracks, weights)

    lines = [
        f"Playlist: {title}",
        f"Arc: {arc_mode} | Optimizer: {optimizer} | Total cost: {total_cost:.2f}",
        "",
    ]

    header = f"{'#':>3}  {'Title':<40}  {'BPM':>5}  {'Energy':>6}  {'Key':>4}  {'Trans.':>6}"
    lines.append(header)
    lines.append("-" * len(header))

    for i, t in enumerate(tracks):
        display_title = f"{t.artist} - {t.title}" if t.artist else t.title
        if len(display_title) > 38:
            display_title = display_title[:35] + "..."
        bpm_str = f"{t.bpm:.0f}" if t.bpm is not None else "?"
        energy_str = f"{t.energy:.2f}" if t.energy is not None else "?"
        key_str = t.key or "?"
        trans_str = f"{trans_scores[i]:.2f}" if trans_scores[i] is not None else "--"

        num = str(i + 1)
        lines.append(
            f"{num:>3}  {display_title:<40}  {bpm_str:>5}  {energy_str:>6}  {key_str:>4}  {trans_str:>6}"
        )

    return "\n".join(lines)


def format_ascii_viz(tracks: list[TrackFeatures], width: int = 60) -> str:
    """Render an ASCII energy curve."""
    if not tracks:
        return ""

    rows = 10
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
    trans_scores, total_cost = _compute_transitions(tracks, weights)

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
                "bpm": round(t.bpm, 1) if t.bpm is not None else None,
                "energy": round(t.energy, 4) if t.energy is not None else None,
                "key": t.key,
                "transition_cost": round(trans_scores[i], 4) if trans_scores[i] is not None else None,
            }
            for i, t in enumerate(tracks)
        ],
    }
    output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
