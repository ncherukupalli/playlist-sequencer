"""Tests for sequencing algorithm."""

import pytest
from playlist_seq.features import TrackFeatures
from playlist_seq.sequencer import (
    arc_penalty,
    generate_peak_valley_targets,
    greedy_sequence,
    sequence,
    total_path_cost,
    transition_cost,
    two_opt_improve,
)


def _make_track(bpm=120, energy=0.5, key="8B", title="Track"):
    return TrackFeatures(artist="Test", title=title, bpm=bpm, energy=energy, key=key)


class TestTransitionCost:
    def test_identical_tracks(self):
        t = _make_track()
        assert transition_cost(t, t) == pytest.approx(0.0)

    def test_symmetric(self):
        a = _make_track(bpm=100, energy=0.3, key="8B")
        b = _make_track(bpm=140, energy=0.7, key="10B")
        assert transition_cost(a, b) == pytest.approx(transition_cost(b, a))

    def test_high_bpm_diff(self):
        a = _make_track(bpm=60)
        b = _make_track(bpm=200)
        c = _make_track(bpm=65)
        assert transition_cost(a, b) > transition_cost(a, c)


class TestArcPenalty:
    def test_wind_down_no_penalty(self):
        a = _make_track(energy=0.8)
        b = _make_track(energy=0.5)
        assert arc_penalty(a, b, "wind-down") == 0.0

    def test_wind_down_penalty(self):
        a = _make_track(energy=0.5)
        b = _make_track(energy=0.8)
        assert arc_penalty(a, b, "wind-down") > 0.0

    def test_build_up_no_penalty(self):
        a = _make_track(energy=0.3)
        b = _make_track(energy=0.7)
        assert arc_penalty(a, b, "build-up") == 0.0

    def test_build_up_penalty(self):
        a = _make_track(energy=0.7)
        b = _make_track(energy=0.3)
        assert arc_penalty(a, b, "build-up") > 0.0


class TestGreedySequence:
    def test_wind_down_starts_high(self):
        tracks = [
            _make_track(energy=0.2, title="Low"),
            _make_track(energy=0.9, title="High"),
            _make_track(energy=0.5, title="Mid"),
        ]
        result = greedy_sequence(tracks, arc_mode="wind-down")
        assert result[0].title == "High"

    def test_build_up_starts_low(self):
        tracks = [
            _make_track(energy=0.9, title="High"),
            _make_track(energy=0.1, title="Low"),
            _make_track(energy=0.5, title="Mid"),
        ]
        result = greedy_sequence(tracks, arc_mode="build-up")
        assert result[0].title == "Low"

    def test_returns_all_tracks(self):
        tracks = [_make_track(title=f"T{i}") for i in range(10)]
        result = greedy_sequence(tracks)
        assert len(result) == 10

    def test_empty_input(self):
        assert greedy_sequence([]) == []


class TestTwoOpt:
    def test_improves_or_matches(self):
        tracks = [
            _make_track(bpm=60, energy=0.1, key="1A", title="T1"),
            _make_track(bpm=180, energy=0.9, key="7B", title="T2"),
            _make_track(bpm=70, energy=0.2, key="2A", title="T3"),
            _make_track(bpm=170, energy=0.8, key="6B", title="T4"),
            _make_track(bpm=80, energy=0.3, key="3A", title="T5"),
        ]
        weights = (0.25, 0.50, 0.25)
        greedy_order = greedy_sequence(tracks, weights)
        opt_order = two_opt_improve(greedy_order, weights)
        assert total_path_cost(opt_order, weights) <= total_path_cost(greedy_order, weights) + 1e-9


class TestSequence:
    def test_greedy_mode(self):
        tracks = [_make_track(title=f"T{i}") for i in range(5)]
        result = sequence(tracks, optimizer="greedy")
        assert len(result) == 5

    def test_greedy_2opt_mode(self):
        tracks = [_make_track(title=f"T{i}", energy=i/5) for i in range(5)]
        result = sequence(tracks, optimizer="greedy+2opt")
        assert len(result) == 5

    def test_peak_valley_mode(self):
        tracks = [_make_track(title=f"T{i}", energy=i / 9) for i in range(10)]
        result = sequence(tracks, arc_mode="peak-valley")
        assert len(result) == 10
        # Energy should rise then fall — last track should be lower than max
        energies = [t.energy for t in result]
        assert energies[-1] < max(energies)

    def test_custom_arc_targets(self):
        targets = [0.9, 0.7, 0.5, 0.3, 0.1]
        tracks = [_make_track(title=f"T{i}", energy=i / 4) for i in range(5)]
        result = sequence(tracks, arc_targets=targets, arc_strength=1.0)
        assert len(result) == 5


class TestPeakValleyTargets:
    def test_length_matches(self):
        for n in [1, 5, 10, 20, 50]:
            targets = generate_peak_valley_targets(n)
            assert len(targets) == n

    def test_peak_in_first_half(self):
        targets = generate_peak_valley_targets(10)
        peak_idx = targets.index(max(targets))
        assert peak_idx <= 5  # peak at ~40%

    def test_starts_low_ends_low(self):
        targets = generate_peak_valley_targets(10)
        assert targets[0] < targets[4]  # starts lower than peak
        assert targets[-1] < targets[4]  # ends lower than peak

    def test_single_track(self):
        assert generate_peak_valley_targets(1) == [0.7]
