"""Tests for Camelot wheel mapping and distance."""

import pytest
from playlist_seq.camelot import camelot_distance, key_string_to_camelot, parse_camelot


class TestParseCamelot:
    def test_valid(self):
        assert parse_camelot("8B") == (8, "B")
        assert parse_camelot("12A") == (12, "A")
        assert parse_camelot("1a") == (1, "A")

    def test_invalid(self):
        with pytest.raises(ValueError):
            parse_camelot("0B")
        with pytest.raises(ValueError):
            parse_camelot("13A")
        with pytest.raises(ValueError):
            parse_camelot("8C")


class TestCamelotDistance:
    def test_same_key(self):
        assert camelot_distance("8B", "8B") == 0.0

    def test_adjacent_same_mode(self):
        d = camelot_distance("8B", "9B")
        assert 0 < d < 0.2  # should be small

    def test_opposite_same_mode(self):
        d = camelot_distance("1B", "7B")
        assert d > 0.4  # max same-mode distance

    def test_cross_mode_same_number(self):
        d = camelot_distance("8B", "8A")
        assert 0 < d < 0.3  # cross-mode at same number = 1 * penalty

    def test_cross_mode_penalty(self):
        same_mode = camelot_distance("8B", "9B")
        cross_mode = camelot_distance("8B", "9A")
        assert cross_mode > same_mode  # cross-mode should cost more

    def test_wrap_around(self):
        d1 = camelot_distance("1B", "12B")
        d2 = camelot_distance("1B", "2B")
        assert abs(d1 - d2) < 0.01  # both are 1 step apart


class TestKeyMapping:
    def test_c_major(self):
        assert key_string_to_camelot("C", "major") == "8B"

    def test_a_minor(self):
        assert key_string_to_camelot("A", "minor") == "8A"

    def test_unknown(self):
        with pytest.raises(ValueError):
            key_string_to_camelot("X", "major")
