from pathlib import Path
from textwrap import dedent

import pytest

from src.MeiToGraph import MeiToGraph
from src.utils import get_frequency


@pytest.fixture
def repo_root():
    return Path(__file__).resolve().parents[1]


def test_parse_real_world_mei(repo_root):
    mei_path = repo_root / "mei" / "Albert_Poulain" / "10000_Clergenton.mei"
    parser = MeiToGraph(str(mei_path))
    parser.parse_mei()

    # Score level assertions
    assert parser.score.composer == "Collecté par Albert Poulain"
    assert parser.score.collection == "Albert Poulain"
    assert parser.score_id == "s1ps6mi5"

    # Voice coverage
    assert len(parser.score.voices) == 1
    voice = parser.score.voices[0]
    assert voice.first_event is not None
    assert voice.first_event.facts[0].frequency == pytest.approx(440.0)

    # Measures and END events
    assert len(parser.top_rhythmic.measures) == 7
    last_measure = parser.top_rhythmic.measures[-1]
    assert any(event.type_ == "END" for events in last_measure.events for event in events)


def test_pipeline_handles_accidentals(tmp_path):
    accidental_mei = dedent(
        """
        <?xml version="1.0" encoding="UTF-8"?>
        <mei xmlns="http://www.music-encoding.org/ns/mei" meiversion="5.0.0-dev">
          <music>
            <body>
              <mdiv>
                <score>
                  <scoreDef>
                    <staffGrp>
                      <staffDef xml:id="P1" n="1">
                        <clef shape="G" line="2" />
                      </staffDef>
                    </staffGrp>
                  </scoreDef>
                  <section>
                    <measure xml:id="m1">
                      <staff n="1">
                        <layer n="1">
                          <note xml:id="n1" dur="4" oct="4" pname="b">
                            <accid accid="f" />
                          </note>
                          <note xml:id="n2" dur="8" oct="4" pname="f" accid.ges="s" />
                          <rest xml:id="r1" dur="4" />
                        </layer>
                      </staff>
                    </measure>
                  </section>
                </score>
              </mdiv>
            </body>
          </music>
        </mei>
        """
    ).strip()

    mei_path = tmp_path / "accidental_test.mei"
    mei_path.write_text(accidental_mei)

    parser = MeiToGraph(str(mei_path))
    parser.parse_mei()

    assert len(parser.score.voices) == 1
    voice = parser.score.voices[0]
    measure = parser.top_rhythmic.measures[0]
    events = measure.events[0]
    assert ("a", "s", 4) in voice.note_set  # B-flat normalised to A sharp
    assert events[0].facts[0].accid == "s"
    assert events[0].facts[0].frequency == pytest.approx(get_frequency("b", "f", 4))
    assert events[1].facts[0].accid is None
    assert events[1].facts[0].accid_ges == "s"
    assert events[1].facts[0].frequency == pytest.approx(get_frequency("f", "s", 4))
    assert events[2].facts[0].type_ == "rest"

    # Ensure END event appended with zero duration
    assert events[-1].type_ == "END"
    assert events[-1].dur == 0
    assert getattr(events[-1], "duration", None) is None
