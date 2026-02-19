"""Sequencing algorithm: greedy nearest-neighbor + 2-opt + arc constraints."""

from __future__ import annotations

import logging
from typing import Optional

from .camelot import camelot_distance
from .features import TrackFeatures

logger = logging.getLogger(__name__)


def transition_cost(
    a: TrackFeatures,
    b: TrackFeatures,
    weights: tuple[float, float, float] = (0.25, 0.50, 0.25),
) -> float:
    """Compute weighted transition cost between two tracks."""
    w_bpm, w_energy, w_key = weights

    delta_bpm = abs((a.bpm or 120) - (b.bpm or 120)) / 180.0
    delta_energy = abs((a.energy or 0.5) - (b.energy or 0.5))
    key_dist = (
        camelot_distance(a.key, b.key) if (a.key and b.key) else 0.5
    )

    return w_bpm * delta_bpm + w_energy * delta_energy + w_key * key_dist


def arc_penalty(
    prev: TrackFeatures,
    curr: TrackFeatures,
    arc_mode: str,
    alpha: float = 2.0,
) -> float:
    """Compute arc constraint penalty."""
    e_prev = prev.energy or 0.5
    e_curr = curr.energy or 0.5

    if arc_mode == "wind-down" and e_curr > e_prev:
        return alpha * (e_curr - e_prev)
    elif arc_mode == "build-up" and e_curr < e_prev:
        return alpha * (e_prev - e_curr)
    return 0.0


def generate_peak_valley_targets(n: int) -> list[float]:
    """Generate a peak-valley energy curve for n tracks.

    Shape: ramp up to peak at ~40% through, then descend.
    Produces a smooth hill: [0.4, 0.7, 1.0, 0.8, 0.5, 0.2, ...]
    """
    if n <= 1:
        return [0.7] * n
    peak_pos = max(1, int(n * 0.4))
    targets = []
    for i in range(n):
        if i <= peak_pos:
            # Ramp up
            targets.append(0.3 + 0.7 * (i / peak_pos))
        else:
            # Ramp down
            remaining = n - 1 - peak_pos
            if remaining > 0:
                targets.append(1.0 - 0.8 * ((i - peak_pos) / remaining))
            else:
                targets.append(0.2)
    return targets


def target_arc_penalty(
    track: TrackFeatures, target_energy: float, strength: float = 0.5
) -> float:
    """Penalty for deviating from a target energy at a given position."""
    return strength * abs((track.energy or 0.5) - target_energy)


def total_path_cost(
    order: list[TrackFeatures],
    weights: tuple[float, float, float],
    arc_mode: str = "none",
    arc_targets: Optional[list[float]] = None,
    arc_strength: float = 0.5,
) -> float:
    """Compute total cost of a track ordering."""
    cost = 0.0
    for i in range(1, len(order)):
        cost += transition_cost(order[i - 1], order[i], weights)
        if arc_mode != "none":
            cost += arc_penalty(order[i - 1], order[i], arc_mode)
    if arc_targets:
        for i, target in enumerate(arc_targets):
            if i < len(order):
                cost += target_arc_penalty(order[i], target, arc_strength)
    return cost


def greedy_sequence(
    tracks: list[TrackFeatures],
    weights: tuple[float, float, float] = (0.25, 0.50, 0.25),
    arc_mode: str = "none",
    arc_targets: Optional[list[float]] = None,
    arc_strength: float = 0.5,
    start_idx: Optional[int] = None,
) -> list[TrackFeatures]:
    """Greedy nearest-neighbor sequencing.

    Starts from the highest-energy track (or user-specified opener),
    then picks the next track with lowest transition cost + arc penalty.
    """
    if not tracks:
        return []

    remaining = list(tracks)

    # Choose starting track
    if start_idx is not None and 0 <= start_idx < len(remaining):
        start = remaining.pop(start_idx)
    elif arc_mode == "wind-down":
        # Start from highest energy
        remaining.sort(key=lambda t: t.energy or 0.5, reverse=True)
        start = remaining.pop(0)
    elif arc_mode == "build-up":
        # Start from lowest energy
        remaining.sort(key=lambda t: t.energy or 0.5)
        start = remaining.pop(0)
    elif arc_targets:
        # Start with track closest to first target
        remaining.sort(key=lambda t: abs((t.energy or 0.5) - arc_targets[0]))
        start = remaining.pop(0)
    else:
        # Default: start from highest energy
        remaining.sort(key=lambda t: t.energy or 0.5, reverse=True)
        start = remaining.pop(0)

    order = [start]

    while remaining:
        last = order[-1]
        pos = len(order)
        best_cost = float("inf")
        best_idx = 0

        for i, candidate in enumerate(remaining):
            c = transition_cost(last, candidate, weights)
            if arc_mode != "none":
                c += arc_penalty(last, candidate, arc_mode)
            if arc_targets and pos < len(arc_targets):
                c += target_arc_penalty(candidate, arc_targets[pos], arc_strength)
            if c < best_cost:
                best_cost = c
                best_idx = i

        order.append(remaining.pop(best_idx))

    return order


def two_opt_improve(
    order: list[TrackFeatures],
    weights: tuple[float, float, float] = (0.25, 0.50, 0.25),
    arc_mode: str = "none",
    arc_targets: Optional[list[float]] = None,
    arc_strength: float = 0.5,
    max_iterations: int = 1000,
) -> list[TrackFeatures]:
    """2-opt local search to improve an existing ordering."""
    n = len(order)
    if n < 4:
        return order

    improved = True
    iterations = 0
    best = list(order)
    best_cost = total_path_cost(best, weights, arc_mode, arc_targets, arc_strength)

    while improved and iterations < max_iterations:
        improved = False
        iterations += 1
        for i in range(1, n - 1):
            for j in range(i + 1, n):
                candidate = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                c = total_path_cost(candidate, weights, arc_mode, arc_targets, arc_strength)
                if c < best_cost - 1e-9:
                    best = candidate
                    best_cost = c
                    improved = True

    logger.info(f"2-opt completed in {iterations} iterations, cost: {best_cost:.4f}")
    return best


def sequence(
    tracks: list[TrackFeatures],
    weights: tuple[float, float, float] = (0.25, 0.50, 0.25),
    optimizer: str = "greedy",
    arc_mode: str = "none",
    arc_targets: Optional[list[float]] = None,
    arc_strength: float = 0.5,
) -> list[TrackFeatures]:
    """Main entry point: sequence tracks using the specified algorithm."""
    # Generate targets for peak-valley if no custom targets provided
    if arc_mode == "peak-valley" and not arc_targets:
        arc_targets = generate_peak_valley_targets(len(tracks))

    order = greedy_sequence(tracks, weights, arc_mode, arc_targets, arc_strength)

    if optimizer == "greedy+2opt":
        order = two_opt_improve(order, weights, arc_mode, arc_targets, arc_strength)

    return order
