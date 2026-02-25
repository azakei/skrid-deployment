import pytest

from skrid_backend.representation.chord import Chord, Duration, Pitch


def test_pitch_requires_class_and_octave_pairing():
    with pytest.raises(ValueError):
        Pitch((None, 4, None))

    with pytest.raises(ValueError):
        Pitch(("c", None, None))

    # Rest should remain valid without an octave
    rest = Pitch("r")
    assert rest.class_ == "r"
    assert rest.octave is None


def test_pitch_and_chord_repr_allow_missing_information():
    pitch = Pitch(None)
    chord = Chord([pitch], Duration(None))

    assert pitch.class_ is None
    assert pitch.octave is None
    assert chord.dur.is_none()
    assert chord.pitches[0] is pitch
