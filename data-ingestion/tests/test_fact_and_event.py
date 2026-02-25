import math

from src.graph.Event import Event
from src.graph.Fact import Fact
from src.utils import get_frequency, get_lowest_fact


def make_fact(id_, class_, octave, accid=None, accid_ges=None, duration=4, dots=0):
    return Fact(
        source="test_source",
        id_=id_,
        type_="note" if class_ is not None else "rest",
        class_=class_,
        octave=octave,
        duration=duration,
        dots=dots,
        accid=accid,
        accid_ges=accid_ges,
        syllable=None,
        grace=None,
        instrument=None,
    )


def test_fact_normalizes_accidental_symbols():
    fact = make_fact("n1", "g", 4, accid="#")
    assert fact.accid == "s"
    fact_staff = make_fact("n2", "c", 4, accid_ges="#")
    assert fact_staff.accid_ges == "s"


def test_fact_frequency_falls_back_to_staff_accidental():
    fact = make_fact("n2", "f", 4, accid=None, accid_ges="s")
    expected = get_frequency("f", "s", 4)
    assert math.isclose(fact.frequency, expected, rel_tol=1e-6)
    assert fact.accid is None
    assert fact.accid_ges == "s"


def test_fact_frequency_uses_written_accidental():
    fact = make_fact("n3", "a", 4, accid="s")
    expected = get_frequency("a", "s", 4)
    assert math.isclose(fact.frequency, expected, rel_tol=1e-6)


def test_get_lowest_fact_handles_accidentals():
    f1 = make_fact("n1", "c", 5, accid=None)
    f2 = make_fact("n2", "b", 4, accid="f")
    f3 = make_fact("n3", "g", 3, accid="s")
    lowest = get_lowest_fact([f1, f2, f3])
    assert lowest is f3


def test_event_links_previous_event_interval_and_ratio():
    low = make_fact("nlow", "c", 4, accid=None)
    high = make_fact("nhigh", "c", 5, accid=None)
    previous = Event(
        source="test_source",
        id_="prev",
        type_="note",
        duration=4,
        dots=0,
        pos=0,
        start=0,
        end=0.25,
        facts=[low],
        voice_nb=1,
    )
    current = Event(
        source="test_source",
        id_="curr",
        type_="note",
        duration=4,
        dots=0,
        pos=0.25,
        start=0.25,
        end=0.5,
        facts=[high],
        voice_nb=1,
    )
    cypher = current.to_cypher("measure", previous)
    assert "interval" in cypher
    # interval should be 12 semitones / 2 (because of code)
    assert "interval: 6" in cypher
    assert "duration_ratio" in cypher
