"""Tests for output formatting."""

import json
import tempfile
from pathlib import Path

import pytest
from playlist_seq.features import TrackFeatures
from playlist_seq.output import (
    _compute_transitions,
    _energy_bar,
    _transition_color,
    export_json,
    format_ascii_viz,
    format_table,
)


def _make_track(bpm=120, energy=0.5, key="8B", artist="Test", title="Track"):
    return TrackFeatures(artist=artist, title=title, bpm=bpm, energy=energy, key=key)


class TestHelpers:
    def test_transition_color_green(self):
        assert _transition_color(0.10) == "green"

    def test_transition_color_yellow(self):
        assert _transition_color(0.20) == "yellow"

    def test_transition_color_red(self):
        assert _transition_color(0.40) == "red"

    def test_energy_bar_full(self):
        bar = _energy_bar(1.0, width=10)
        assert "\u2588" * 10 in bar

    def test_energy_bar_empty(self):
        bar = _energy_bar(0.0, width=10)
        assert "\u2591" * 10 in bar

    def test_compute_transitions(self):
        tracks = [_make_track(energy=0.8), _make_track(energy=0.2)]
        scores, total = _compute_transitions(tracks, (0.25, 0.50, 0.25))
        assert scores[0] is None
        assert scores[1] > 0
        assert total == pytest.approx(scores[1])


class TestFormatTable:
    def test_contains_header(self):
        tracks = [_make_track(title="Song A"), _make_track(title="Song B")]
        table = format_table(tracks, "My Playlist", "none", "greedy", (0.25, 0.50, 0.25))
        assert "My Playlist" in table
        assert "Song A" in table
        assert "Song B" in table

    def test_single_track(self):
        tracks = [_make_track(title="Only One")]
        table = format_table(tracks, "Solo", "none", "greedy", (0.25, 0.50, 0.25))
        assert "Only One" in table
        assert "--" in table  # first track has no transition


class TestAsciiViz:
    def test_empty(self):
        assert format_ascii_viz([]) == ""

    def test_has_energy_label(self):
        tracks = [_make_track(energy=0.5), _make_track(energy=0.8)]
        viz = format_ascii_viz(tracks)
        assert "Energy" in viz

    def test_has_track_numbers(self):
        tracks = [_make_track() for _ in range(3)]
        viz = format_ascii_viz(tracks)
        assert "1" in viz
        assert "3" in viz


class TestExportJson:
    def test_valid_json(self):
        tracks = [_make_track(title="A"), _make_track(title="B")]
        path = Path("/tmp/test_playlist_export.json")
        try:
            export_json(tracks, "Test", "none", "greedy", (0.25, 0.50, 0.25), path)
            data = json.loads(path.read_text())
            assert data["playlist"] == "Test"
            assert len(data["tracks"]) == 2
            assert data["tracks"][0]["transition_cost"] is None
            assert data["tracks"][1]["transition_cost"] is not None
        finally:
            path.unlink(missing_ok=True)
