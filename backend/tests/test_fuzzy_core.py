#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import math
import sys
from pathlib import Path
import types

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from skrid_backend.core.fuzzy_computation import (
    aggregate_degrees,
    aggregate_note_degrees,
    aggregate_sequence_degrees,
    duration_degree_with_multiplicative_factor,
    find_duration_range_multiplicative_factor_sym,
    find_duration_ratio_range,
    pitch_degree,
    pitch_degree_with_intervals,
    sequencing_degree,
)
from skrid_backend.core.note_calculations import (
    calculate_chord_intervals,
    calculate_dur_ratios_list,
    calculate_intervals_list,
)
from skrid_backend.representation.duration import Duration
from skrid_backend.representation.pitch import Pitch


class TestDurationRange:
    def test_factor_greater_than_one(self):
        minimum, maximum = find_duration_range_multiplicative_factor_sym(0.25, 2)

        assert minimum == pytest.approx(0.125)
        assert maximum == pytest.approx(0.5)

    def test_factor_smaller_than_one(self):
        minimum, maximum = find_duration_range_multiplicative_factor_sym(0.25, 0.5)

        assert minimum == pytest.approx(0.125)
        assert maximum == pytest.approx(0.5)
    
    def test_factor_for_dotted_duration(self):
        minimum, maximum = find_duration_range_multiplicative_factor_sym(0.375, 2)

        assert minimum == pytest.approx(0.1875)
        assert maximum == pytest.approx(0.75)
    
    def test_with_homothety_duration_ratio(self):
        minimum, maximum = find_duration_ratio_range(0.5, 3)

        assert minimum == pytest.approx(1.0 / 6)
        assert maximum == pytest.approx(1.5)

    def test_alpha_scaling(self):
        minimum, maximum = find_duration_range_multiplicative_factor_sym(0.25, 2, alpha=0.5)

        assert minimum == pytest.approx(1.0 / 6)
        assert maximum == pytest.approx(0.375)

    def test_no_spread_when_factor_is_one(self):
        assert find_duration_range_multiplicative_factor_sym(0.25, 1) == (0.25, 0.25)

    @pytest.mark.parametrize("alpha", [-0.1, 1.1])
    def test_alpha_out_of_bounds(self, alpha):
        with pytest.raises(ValueError):
            find_duration_range_multiplicative_factor_sym(0.25, 2, alpha=alpha)


class TestPitchDegree:
    def test_exact_match_with_accidentals(self):
        reference = Pitch(("c", 4, "#"))
        enharmonic = Pitch(("d", 4, "b"))

        assert pitch_degree(reference, enharmonic, pitch_gap=0.5) == pytest.approx(1.0)

    def test_within_pitch_gap(self):
        reference = Pitch(("c", 4, "#"))
        target = Pitch(("d", 4))

        degree = pitch_degree(reference, target, pitch_gap=1.0)

        assert degree == pytest.approx(0.5)

    def test_outside_pitch_gap(self):
        reference = Pitch(("c", 4))
        target = Pitch(("g", 4))

        assert pitch_degree(reference, target, pitch_gap=1.0) == 0.0

    def test_reference_with_missing_pitch_information_is_unrestricted(self):
        reference = Pitch(None)
        target = Pitch(("g", 4))

        assert pitch_degree(reference, target, pitch_gap=1.0) == pytest.approx(1.0)

    def test_zero_pitch_gap_returns_perfect_match_only(self):
        reference = Pitch(("c", 4))
        target = Pitch(("g", 5))

        assert pitch_degree(reference, target, pitch_gap=0.0) == 0.0
        assert pitch_degree(reference, reference, pitch_gap=0.0) == 1.0


class TestPitchDegreeWithIntervals:
    def test_none_interval_is_perfect_match(self):
        assert pitch_degree_with_intervals(None, 3, pitch_gap=0.5) == pytest.approx(1.0)

    def test_within_gap(self):
        assert pitch_degree_with_intervals(1.0, 1.25, pitch_gap=1.0) == pytest.approx(0.75)

    def test_exceeding_gap(self):
        assert pitch_degree_with_intervals(0.0, 2.0, pitch_gap=1.0) == 0.0


class TestDurationDegree:
    def test_duration_exceeding_factor_returns_zero(self):
        expected = Duration(4)
        actual = Duration(8)

        assert duration_degree_with_multiplicative_factor(expected, actual, factor=2) == pytest.approx(0.0)

    def test_duration_within_factor_window_without_dots(self):
        expected = Duration(4)
        actual = Duration(2)

        assert duration_degree_with_multiplicative_factor(expected, actual, factor=3) == pytest.approx(0.5)
    
    def test_duration_within_factor_window_with_dots(self):
        expected = Duration(4, dots=1)
        actual = Duration(4)

        assert duration_degree_with_multiplicative_factor(expected, actual, factor=2) == pytest.approx(0.5)

    def test_factor_one_requires_exact_match(self):
        expected = Duration(4)
        actual = Duration(8)

        assert duration_degree_with_multiplicative_factor(expected, actual, factor=1.0) == 0.0
        assert duration_degree_with_multiplicative_factor(expected, expected, factor=1.0) == 1.0
    
    def test_with_homothety(self):
        expected_ratio = 0.5
        actual_ratio = 1.0

        assert duration_degree_with_multiplicative_factor(expected_ratio, actual_ratio, factor=3) == pytest.approx(0.5)
        assert duration_degree_with_multiplicative_factor(expected_ratio, actual_ratio, factor=2) == pytest.approx(0.0)

    def test_missing_expected_duration_is_unrestricted(self):
        actual = Duration(4)

        assert duration_degree_with_multiplicative_factor(None, actual, factor=2) == pytest.approx(1.0)

class TestSequencingDegree:
    def test_no_gap(self):
        assert sequencing_degree(0.0, 0.0, max_gap=0.5) == pytest.approx(1.0)

    def test_within_gap(self):
        assert sequencing_degree(0.0, 0.25, max_gap=0.5) == pytest.approx(0.5)

    def test_gap_equal_to_threshold(self):
        assert sequencing_degree(0.0, 0.5, max_gap=0.5) == pytest.approx(0.0)

    def test_gap_larger_than_threshold(self):
        assert sequencing_degree(0.0, 1.0, max_gap=0.5) == pytest.approx(0.0)

    def test_zero_gap_parameter_returns_perfect_match_only(self):
        assert sequencing_degree(0.0, 10.0, max_gap=0.0) == pytest.approx(0.0)


class TestAggregators:
    def test_aggregate_note_degrees(self):
        assert aggregate_note_degrees(min, 0.5, 0.8, 1.0) == 0.5

    def test_aggregate_sequence_degrees(self):
        assert aggregate_sequence_degrees(max, [0.5, 0.75, 0.2]) == 0.75

    def test_aggregate_degrees(self):
        aggregator = lambda *values: math.prod(values)
        # aggregate_degrees uses round2 internally, so we use 0.08 instead of 0.075
        assert aggregate_degrees(aggregator, [0.5, 0.75, 0.2]) == pytest.approx(0.08)


class TestTranspositionHelpers:
    def test_calculate_intervals_list_handles_accidentals_and_rests(self):
        notes_dict = {
            "Event1": {"type": "Event", "children": ["Fact1"], "dur": 4, "dots": 1},
            "Fact1": {"type": "Fact", "class": "c", "octave": 4, "accid": "#"},
            "Event2": {"type": "Event", "children": ["Fact2"], "dur": 8, "dots": 0},
            "Fact2": {"type": "Fact", "class": "d", "octave": 4},
            "Event3": {"type": "Event", "children": ["Fact3"], "dur": 4, "dots": 0},
            "Fact3": {"type": "rest"},
        }

        intervals = calculate_intervals_list(notes_dict)

        assert intervals[0] == pytest.approx(0.5)
        assert intervals[1] is None

    def test_calculate_chord_intervals_mixed_accidental_sources(self):
        notes_dict = {
            "Event1": {
                "type": "Event",
                "children": ["PitchA", "PitchB"],
            },
            "PitchA": {
                "type": "Fact",
                "class": "c",
                "octave": 4,
                "accid": "#",
            },
            "PitchB": {
                "type": "Fact",
                "class": "e",
                "octave": 4,
                "accid_ges": "b",
            },
        }

        conditions = calculate_chord_intervals(notes_dict)

        assert conditions == ["PitchB.halfTonesFromA4 - PitchA.halfTonesFromA4 = 2"]


class TestHomothetyHelpers:
    def test_calculate_duration_ratios_with_dotted_notes(self):
        notes_dict = {
            "Event1": {"type": "Event", "dur": 4, "dots": 1},
            "Event2": {"type": "Event", "dur": 8, "dots": 0},
            "Event3": {"type": "Event", "dur": 4, "dots": 0},
        }

        ratios = calculate_dur_ratios_list(notes_dict)

        assert ratios[0] == pytest.approx(1 / 3)
        assert ratios[1] == pytest.approx(2.0)

