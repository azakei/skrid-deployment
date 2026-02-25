import math

import pytest

from src.utils import (
    calculate_note_interval,
    convert_note_to_sharp,
    get_frequency,
)


@pytest.mark.parametrize(
    "note, octave, expected_class, expected_octave",
    [
        ("c", 4, "c", 4),  # no accidental
        ("b#", 3, "c", 4),  # wrap to next octave
        ("bf", 4, "a#", 4),  # flat converted to sharp equivalent
        ("gff", 5, "f", 5),  # double flat lowered by whole tone
        ("fx", 4, "g", 4),  # double sharp raises to the natural enharmonic
        ("as", 4, "a#", 4),  # direct sharp notation preserved
        ("cs", 5, "c#", 5),
        ("dts", 4, "f", 4),  # triple sharp (d + 3 semitones)
    ],
)
def test_convert_note_to_sharp(note, octave, expected_class, expected_octave):
    cls, octv = convert_note_to_sharp(note, octave)
    assert cls == expected_class
    assert octv == expected_octave


@pytest.mark.parametrize(
    "args, expected",
    [
        (("a", None, 4, "a", None, 4), 0),
        (("c", "s", 4, "d", None, 4), 1),
        (("c", None, 4, "b", "f", 4), 10),  # C to Bb is 10 semitones up
        (("b", None, 3, "c", None, 4), 1),
        (("f", None, 4, "e", None, 4), -1),
        (("g", "f", 4, "f", "s", 4), 0),
    ],
)
def test_calculate_note_interval(args, expected):
    assert calculate_note_interval(*args) == expected


@pytest.mark.parametrize(
    "class_, accidental, octave, expected",
    [
        ("a", None, 4, 440.0),
        ("c", None, 4, 261.63),
        ("c", "s", 4, 277.18),
        ("b", "f", 3, 233.08),
        ("f", "x", 4, 392.0),  # F double sharp equals G natural
    ],
)
def test_get_frequency(class_, accidental, octave, expected):
    freq = get_frequency(class_, accidental, octave)
    assert freq == expected
