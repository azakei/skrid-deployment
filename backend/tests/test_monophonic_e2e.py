#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""End-to-end tests for monophonic fuzzy queries.

These tests exercise the complete fuzzy → crisp reformulation pipeline against a
real Neo4j instance. They are only executed when the special dataset containing
the score ``10361_Belle_nous_irons_dans_tes_verts_prs.mei`` is available. To run
them locally make sure this dataset is loaded in Neo4j (for example by applying
the dedicated Cypher dump) so that the score node exists before executing the
test suite.
"""

from __future__ import annotations

import copy
import os
from typing import Iterable, Sequence

import pytest

from skrid_backend.core.process_results import process_results_to_dict, process_results_to_text
from skrid_backend.core.reformulation_V3 import reformulate_fuzzy_query
from skrid_backend.db.neo4j_connection import run_query
from skrid_backend.representation.chord import Chord
from skrid_backend.representation.duration import Duration
from skrid_backend.representation.pitch import Pitch
from skrid_backend.utils import create_query_from_list_of_notes


SOURCE_NAME_1 = "10361_Belle_nous_irons_dans_tes_verts_prs.mei"
SOURCE_NAME_2 = "bwv2.6.mei"


def _build_chords(
    specs: Sequence[tuple[Iterable[str | None], int | None, int | None]]
) -> list[Chord]:
    """Convert a compact specification into :class:`Chord` objects."""

    chords: list[Chord] = []

    for pitch_names, duration, dots in specs:
        pitches = [Pitch(name) for name in pitch_names]
        chords.append(Chord(pitches, Duration(duration, dots)))

    return chords


def _create_monophonic_result(
    driver,
    specs: Sequence[tuple[Iterable[str], int, int | None]],
    *,
    pitch_distance: float = 0.0,
    duration_factor: float = 1.0,
    duration_gap: float = 0.0,
    allow_transposition: bool = False,
    allow_homothety: bool = False,
    alpha: float = 0.0,
):
    """Run a fuzzy query defined by *specs* and return database + fuzzy output."""

    chords = _build_chords(specs)

    fuzzy_query = create_query_from_list_of_notes(
        chords,
        pitch_distance,
        duration_factor,
        duration_gap,
        alpha,
        allow_transposition,
        allow_homothety,
        incipit_only=False,
    )

    crisp_query = reformulate_fuzzy_query(fuzzy_query)
    result = run_query(driver, crisp_query)

    return result, fuzzy_query


def _standardise_accidental(accid: str | None) -> str | None:
    """Normalise accidentals so that ``None`` and ``'n'`` are treated equally."""

    if accid in {None, "", "n"}:
        return None
    return accid


def _normalise_dots(value: int | None) -> int:
    """Convert ``None`` (absence of dots) to the integer ``0`` for comparisons."""

    return 0 if value in (None, 0) else int(value)


def _summarise_match(match: dict) -> dict:
    """Create a deterministic summary of a processed match structure."""

    summary = {
        "source": match["source"],
        "start": match["start"],
        "end": match["end"],
        "overall_degree": match["overall_degree"],
        "notes": [],
    }

    for note in match["notes"]:
        note_info = note["note"]
        pitch_info = note_info["pitches"][0]

        summary["notes"].append(
            {
                "id": note_info["id"],
                "pitch": (
                    pitch_info["class"],
                    pitch_info["octave"],
                    _standardise_accidental(pitch_info.get("accid")),
                ),
                "dur": note_info["dur"],
                "dots": _normalise_dots(note_info.get("dots")),
                "start": note_info["start"],
                "end": note_info["end"],
                "pitch_deg": note["pitch_deg"],
                "duration_deg": note["duration_deg"],
                "sequencing_deg": note["sequencing_deg"],
                "note_deg": note["note_deg"],
            }
        )

    return summary


def _assert_match_summary(actual: dict, expected: dict) -> None:
    """Assert two summaries match, allowing slight floating point differences."""

    assert actual["source"] == expected["source"]
    assert actual["start"] == pytest.approx(expected["start"])
    assert actual["end"] == pytest.approx(expected["end"])
    assert actual["overall_degree"] == pytest.approx(expected["overall_degree"])

    assert len(actual["notes"]) == len(expected["notes"])

    for actual_note, expected_note in zip(actual["notes"], expected["notes"]):
        assert actual_note["id"] == expected_note["id"]
        assert actual_note["pitch"] == expected_note["pitch"]
        assert actual_note["dur"] == expected_note["dur"]
        assert actual_note["dots"] == expected_note["dots"]
        assert actual_note["start"] == pytest.approx(expected_note["start"])
        assert actual_note["end"] == pytest.approx(expected_note["end"])
        assert actual_note["pitch_deg"] == pytest.approx(expected_note["pitch_deg"])
        assert actual_note["duration_deg"] == pytest.approx(expected_note["duration_deg"])
        assert actual_note["sequencing_deg"] == pytest.approx(expected_note["sequencing_deg"])
        assert actual_note["note_deg"] == pytest.approx(expected_note["note_deg"])


BASE_NOTE_SPECS: list[tuple[list[str], int, int | None]] = [
    (["g/4"], 8, None),
    (["b/4"], 16, None),
    (["c/5"], 16, None),
    (["d/5"], 8, None),
]


BASE_EXPECTED_SUMMARY = {
    "source": SOURCE_NAME_1,
    "start": 2.125,
    "end": 2.5,
    "overall_degree": 1.0,
    "notes": [
        {
            "id": "n14lw9js",
            "pitch": ("g", 4, None),
            "dur": 8,
            "dots": 0,
            "start": 2.125,
            "end": 2.25,
            "pitch_deg": 1.0,
            "duration_deg": 1.0,
            "sequencing_deg": 1.0,
            "note_deg": 1.0,
        },
        {
            "id": "nhygz09",
            "pitch": ("b", 4, None),
            "dur": 16,
            "dots": 0,
            "start": 2.25,
            "end": 2.3125,
            "pitch_deg": 1.0,
            "duration_deg": 1.0,
            "sequencing_deg": 1.0,
            "note_deg": 1.0,
        },
        {
            "id": "n143drgj",
            "pitch": ("c", 5, None),
            "dur": 16,
            "dots": 0,
            "start": 2.3125,
            "end": 2.375,
            "pitch_deg": 1.0,
            "duration_deg": 1.0,
            "sequencing_deg": 1.0,
            "note_deg": 1.0,
        },
        {
            "id": "n18n9u39",
            "pitch": ("d", 5, None),
            "dur": 8,
            "dots": 0,
            "start": 2.375,
            "end": 2.5,
            "pitch_deg": 1.0,
            "duration_deg": 1.0,
            "sequencing_deg": 1.0,
            "note_deg": 1.0,
        },
    ],
}


def _transpose_specs(
    specs: Sequence[tuple[Iterable[str], int, int | None]], semitones: int
) -> list[tuple[list[str], int, int | None]]:
    """Return a copy of *specs* transposed by *semitones* semitones."""

    transposed: list[tuple[list[str], int, int | None]] = []

    for pitch_names, duration, dots in specs:
        shifted = []
        for name in pitch_names:
            pitch = Pitch(name)
            pitch.add_semitones(semitones)
            shifted.append(str(pitch))
        transposed.append((shifted, duration, dots))

    return transposed


def _scale_durations(
    specs: Sequence[tuple[Iterable[str], int, int | None]], multiplier: float
) -> list[tuple[list[str], int, int | None]]:
    """Scale each duration denominator by ``multiplier``."""

    scaled: list[tuple[list[str], int, int | None]] = []

    for pitch_names, duration, dots in specs:
        new_duration = int(round(duration * multiplier))
        scaled.append((list(pitch_names), new_duration, dots))

    return scaled


@pytest.fixture(scope="module")
def neo4j_driver():
    neo4j = pytest.importorskip(
        "neo4j", reason="Neo4j driver is required for polyphonic end-to-end tests"
    )

    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "12345678")

    driver = neo4j.GraphDatabase.driver(uri, auth=(user, password))

    try:
        with driver.session() as session:
            records = session.run(
                "MATCH (s:Score ) RETURN s.source AS source"
            )
            sources = [record["source"] for record in records]

    except neo4j.exceptions.Neo4jError:
        driver.close()
        pytest.skip(
            "Unable to connect to Neo4j or run validation query. Ensure the"
            " database is online and the connection credentials are correct."
        )

    if len(sources) != 2 or SOURCE_NAME_2 not in sources or SOURCE_NAME_1 not in sources:
        driver.close()
        pytest.skip(
            "Required polyphonic dataset is not loaded. Load the dataset that"
            f" contains the score '{SOURCE_NAME_2}' before running these tests."
        )

    try:
        yield driver
    finally:
        driver.close()


def test_exact_sequence_with_default_parameters(neo4j_driver):
    result, fuzzy_query = _create_monophonic_result(neo4j_driver, BASE_NOTE_SPECS)

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 1

    summary = _summarise_match(processed[0])
    _assert_match_summary(summary, BASE_EXPECTED_SUMMARY)

    text_output = process_results_to_text(result, fuzzy_query).strip()
    expected_text = (
        "Source: 10361_Belle_nous_irons_dans_tes_verts_prs.mei, Start: 2.125, End: 2.5, Overall Degree: 1.0\n"
        "  Note 1: ['g/4'] 8 start=2.125, end=2.25 id=n14lw9js\n"
        "    Pitch Degree: 1.0\n"
        "    Duration Degree: 1.0\n"
        "    Sequencing Degree: 1.0\n"
        "    Aggregated Note Degree: 1.0\n"
        "  Note 2: ['b/4'] 16 start=2.25, end=2.3125 id=nhygz09\n"
        "    Pitch Degree: 1.0\n"
        "    Duration Degree: 1.0\n"
        "    Sequencing Degree: 1.0\n"
        "    Aggregated Note Degree: 1.0\n"
        "  Note 3: ['c/5'] 16 start=2.3125, end=2.375 id=n143drgj\n"
        "    Pitch Degree: 1.0\n"
        "    Duration Degree: 1.0\n"
        "    Sequencing Degree: 1.0\n"
        "    Aggregated Note Degree: 1.0\n"
        "  Note 4: ['d/5'] 8 start=2.375, end=2.5 id=n18n9u39\n"
        "    Pitch Degree: 1.0\n"
        "    Duration Degree: 1.0\n"
        "    Sequencing Degree: 1.0\n"
        "    Aggregated Note Degree: 1.0"
    )
    assert text_output == expected_text


def test_exact_sequence_with_transposition(neo4j_driver):
    transposed_specs = _transpose_specs(BASE_NOTE_SPECS, 2)
    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        transposed_specs,
        allow_transposition=True,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 1

    summary = _summarise_match(processed[0])
    _assert_match_summary(summary, BASE_EXPECTED_SUMMARY)


def test_exact_sequence_with_time_homothety(neo4j_driver):
    scaled_specs = _scale_durations(BASE_NOTE_SPECS, 2)
    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        scaled_specs,
        allow_homothety=True,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 1

    summary = _summarise_match(processed[0])
    _assert_match_summary(summary, BASE_EXPECTED_SUMMARY)


def test_pitch_tolerance_without_accidental(neo4j_driver):
    tolerant_specs = copy.deepcopy(BASE_NOTE_SPECS)
    tolerant_specs[0] = (["a/4"], 8, None)

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        tolerant_specs,
        pitch_distance=2.0,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 2

    summary = _summarise_match(processed[1])

    expected = copy.deepcopy(BASE_EXPECTED_SUMMARY)
    expected["overall_degree"] = 0.5
    expected["notes"][0]["pitch_deg"] = 0.5
    expected["notes"][0]["note_deg"] = 0.5

    _assert_match_summary(summary, expected)


def test_pitch_tolerance_with_accidental(neo4j_driver):
    tolerant_specs = copy.deepcopy(BASE_NOTE_SPECS)
    tolerant_specs[0] = (["f#/4"], 8, None)

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        tolerant_specs,
        pitch_distance=2.0,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 2

    summary = _summarise_match(processed[0])

    expected = copy.deepcopy(BASE_EXPECTED_SUMMARY)
    expected["overall_degree"] = 0.75
    expected["notes"][0]["pitch_deg"] = 0.75
    expected["notes"][0]["note_deg"] = 0.75

    _assert_match_summary(summary, expected)


def test_duration_tolerance_without_dots(neo4j_driver):
    tolerant_specs = copy.deepcopy(BASE_NOTE_SPECS)
    tolerant_specs[0] = (["g/4"], 4, None)

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        tolerant_specs,
        duration_factor=3.0,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 1

    summary = _summarise_match(processed[0])

    expected = copy.deepcopy(BASE_EXPECTED_SUMMARY)
    expected["overall_degree"] = 0.5
    expected["notes"][0]["duration_deg"] = 0.5
    expected["notes"][0]["note_deg"] = 0.5

    _assert_match_summary(summary, expected)


def test_duration_tolerance_with_dots(neo4j_driver):
    tolerant_specs = copy.deepcopy(BASE_NOTE_SPECS)
    tolerant_specs[0] = (["g/4"], 8, 1)

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        tolerant_specs,
        duration_factor=2.0,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 1

    summary = _summarise_match(processed[0])

    expected = copy.deepcopy(BASE_EXPECTED_SUMMARY)
    expected["overall_degree"] = 0.5
    expected["notes"][0]["duration_deg"] = 0.5
    expected["notes"][0]["note_deg"] = 0.5

    _assert_match_summary(summary, expected)


def test_duration_gap_skips_intermediate_event(neo4j_driver):
    gap_specs = [
        (["g/4"], 8, None),
        (["b/4"], 16, None),
        (["c/5"], 16, None),
        (["c/5"], 8, None),
    ]

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        gap_specs,
        duration_gap=0.25,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 1

    summary = _summarise_match(processed[0])

    expected = {
        "source": SOURCE_NAME_1,
        "start": 2.125,
        "end": 2.625,
        "overall_degree": 0.5,
        "notes": [
            {
                "id": "n14lw9js",
                "pitch": ("g", 4, None),
                "dur": 8,
                "dots": 0,
                "start": 2.125,
                "end": 2.25,
                "pitch_deg": 1.0,
                "duration_deg": 1.0,
                "sequencing_deg": 1.0,
                "note_deg": 1.0,
            },
            {
                "id": "nhygz09",
                "pitch": ("b", 4, None),
                "dur": 16,
                "dots": 0,
                "start": 2.25,
                "end": 2.3125,
                "pitch_deg": 1.0,
                "duration_deg": 1.0,
                "sequencing_deg": 1.0,
                "note_deg": 1.0,
            },
            {
                "id": "n143drgj",
                "pitch": ("c", 5, None),
                "dur": 16,
                "dots": 0,
                "start": 2.3125,
                "end": 2.375,
                "pitch_deg": 1.0,
                "duration_deg": 1.0,
                "sequencing_deg": 1.0,
                "note_deg": 1.0,
            },
            {
                "id": summary["notes"][3]["id"],  # Deterministic but only known at runtime
                "pitch": ("c", 5, None),
                "dur": 8,
                "dots": 0,
                "start": 2.5,
                "end": 2.625,
                "pitch_deg": 1.0,
                "duration_deg": 1.0,
                "sequencing_deg": 0.5,
                "note_deg": 0.5,
            },
        ],
    }

    _assert_match_summary(summary, expected)


def test_pitch_tolerance_with_transposition_without_accidental(neo4j_driver):
    tolerant_specs = _transpose_specs(BASE_NOTE_SPECS, 2)
    tolerant_specs[1] = (["c/5"], tolerant_specs[1][1], tolerant_specs[1][2])

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        tolerant_specs,
        pitch_distance=1.0,
        allow_transposition=True,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 2

    summary = _summarise_match(processed[0])

    expected = copy.deepcopy(BASE_EXPECTED_SUMMARY)
    expected["overall_degree"] = 0.5
    expected["notes"][1]["pitch_deg"] = 0.5
    expected["notes"][1]["note_deg"] = 0.5
    expected["notes"][2]["pitch_deg"] = 0.5
    expected["notes"][2]["note_deg"] = 0.5

    _assert_match_summary(summary, expected)


def test_pitch_tolerance_with_transposition_with_accidental(neo4j_driver):
    tolerant_specs = _transpose_specs(BASE_NOTE_SPECS, 2)
    tolerant_specs[2] = (["d#/5"], tolerant_specs[2][1], tolerant_specs[2][2])

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        tolerant_specs,
        pitch_distance=1.0,
        allow_transposition=True,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 1

    summary = _summarise_match(processed[0])

    expected = copy.deepcopy(BASE_EXPECTED_SUMMARY)
    expected["overall_degree"] = 0.5
    expected["notes"][2]["pitch_deg"] = 0.5
    expected["notes"][2]["note_deg"] = 0.5
    expected["notes"][3]["pitch_deg"] = 0.5
    expected["notes"][3]["note_deg"] = 0.5

    _assert_match_summary(summary, expected)


def test_duration_tolerance_with_homothety_without_dots(neo4j_driver):
    tolerant_specs = [
        (["g/4"], 4, None),
        (["b/4"], 8, None),
        (["c/5"], 4, None),
        (["d/5"], 4, None),
    ]

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        tolerant_specs,
        duration_factor=3.0,
        allow_homothety=True,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 1

    summary = _summarise_match(processed[0])

    expected = copy.deepcopy(BASE_EXPECTED_SUMMARY)
    expected["overall_degree"] = 0.5
    expected["notes"][2]["duration_deg"] = 0.5
    expected["notes"][2]["note_deg"] = 0.5
    expected["notes"][3]["duration_deg"] = 0.5
    expected["notes"][3]["note_deg"] = 0.5

    _assert_match_summary(summary, expected)


def test_duration_tolerance_with_homothety_with_dots(neo4j_driver):
    tolerant_specs = [
        (["g/4"], 4, 1),
        (["b/4"], 8, None),
        (["c/5"], 8, None),
        (["d/5"], 4, None),
    ]

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        tolerant_specs,
        duration_factor=2.0,
        allow_homothety=True,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert len(processed) == 1

    summary = _summarise_match(processed[0])

    expected = copy.deepcopy(BASE_EXPECTED_SUMMARY)
    expected["overall_degree"] = 0.5
    expected["notes"][1]["duration_deg"] = 0.5
    expected["notes"][1]["note_deg"] = 0.5

    _assert_match_summary(summary, expected)


def test_sequence_with_unspecified_pitches(neo4j_driver):
    unspecified_pitch_specs = [
        ([None], 8, None),
        ([None], 16, None),
        ([None], 16, None),
        ([None], 8, None),
    ]

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        unspecified_pitch_specs,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert processed

    summary = _summarise_match(processed[0])
    assert len(summary["notes"]) == len(unspecified_pitch_specs)


def test_sequence_with_unspecified_durations(neo4j_driver):
    unspecified_duration_specs = [
        (["g/4"], None, None),
        (["b/4"], None, None),
        (["c/5"], None, None),
        (["d/5"], None, None),
    ]

    result, fuzzy_query = _create_monophonic_result(
        neo4j_driver,
        unspecified_duration_specs,
    )

    processed = process_results_to_dict(result, fuzzy_query)
    assert processed

    summary = _summarise_match(processed[0])
    assert len(summary["notes"]) == len(unspecified_duration_specs)

