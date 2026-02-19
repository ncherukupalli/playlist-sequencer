"""Tests for feature extraction utilities."""

import pytest
from playlist_seq.features import (
    TrackFeatures,
    apply_manual_overrides,
    clamp_bpm,
    compute_energy_composite,
    normalize_energy_across_playlist,
)


class TestClampBpm:
    def test_normal(self):
        assert clamp_bpm(120) == 120.0

    def test_too_low(self):
        assert clamp_bpm(20) == 40.0

    def test_too_high(self):
        assert clamp_bpm(300) == 220.0


class TestEnergyComposite:
    def test_weighted_sum(self):
        result = compute_energy_composite(1.0, 1.0, 1.0)
        assert result == pytest.approx(1.0)

    def test_weights(self):
        result = compute_energy_composite(0.5, 0.0, 0.0)
        assert result == pytest.approx(0.25)


class TestNormalize:
    def test_normalize(self):
        tracks = [
            TrackFeatures(artist="A", title="T1", energy=10.0),
            TrackFeatures(artist="A", title="T2", energy=20.0),
            TrackFeatures(artist="A", title="T3", energy=30.0),
        ]
        normalize_energy_across_playlist(tracks)
        assert tracks[0].energy == pytest.approx(0.0)
        assert tracks[1].energy == pytest.approx(0.5)
        assert tracks[2].energy == pytest.approx(1.0)

    def test_all_same(self):
        tracks = [
            TrackFeatures(artist="A", title="T1", energy=5.0),
            TrackFeatures(artist="A", title="T2", energy=5.0),
        ]
        normalize_energy_across_playlist(tracks)
        assert tracks[0].energy == pytest.approx(0.5)

    def test_single_track(self):
        tracks = [TrackFeatures(artist="A", title="T1", energy=5.0)]
        normalize_energy_across_playlist(tracks)
        assert tracks[0].energy == 5.0  # unchanged


class TestManualOverrides:
    def test_override_bpm(self):
        tf = TrackFeatures(artist="A", title="T", bpm=100)
        tf = apply_manual_overrides(tf, {"bpm": 130})
        assert tf.bpm == 130.0

    def test_override_clamps(self):
        tf = TrackFeatures(artist="A", title="T")
        tf = apply_manual_overrides(tf, {"bpm": 999})
        assert tf.bpm == 220.0

    def test_null_doesnt_override(self):
        tf = TrackFeatures(artist="A", title="T", bpm=100)
        tf = apply_manual_overrides(tf, {"bpm": None})
        assert tf.bpm == 100.0


class TestTrackFeatures:
    def test_is_complete(self):
        t = TrackFeatures(artist="A", title="T", bpm=120, energy=0.5, key="8B")
        assert t.is_complete

    def test_is_incomplete(self):
        t = TrackFeatures(artist="A", title="T", bpm=120)
        assert not t.is_complete
