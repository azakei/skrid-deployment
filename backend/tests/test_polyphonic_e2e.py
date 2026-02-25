#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""End-to-end tests for polyphonic fuzzy queries.

These tests focus on exercising the polyphonic combination pipeline using a real
Neo4j instance. They are only executed when the dataset containing the score
``bwv2.6.mei`` is available. To run them locally make sure this dataset is
loaded in Neo4j (for example by applying the dedicated Cypher dump) so that the
score node exists before executing the test suite.
"""

from __future__ import annotations

import os
from typing import Iterable, Sequence

import pytest

from skrid_backend.core.combine_queries import combine_polyphonic_queries
from skrid_backend.core.process_polyphonic_results import (
    process_polyphonic_results_to_dict,
    process_polyphonic_results_to_text,
)
from skrid_backend.core.reformulation_V3 import reformulate_fuzzy_query
from skrid_backend.db.neo4j_connection import run_query
from skrid_backend.representation.chord import Chord
from skrid_backend.representation.duration import Duration
from skrid_backend.representation.pitch import Pitch
from skrid_backend.utils import create_query_from_list_of_notes

SOURCE_NAME_1 = "10361_Belle_nous_irons_dans_tes_verts_prs.mei"
SOURCE_NAME_2 = "bwv2.6.mei"

VOICE_1_PATTERN: list[tuple[list[str], int, int | None]] = [
    (["a#/4"], 4, 0),
    (["a/4"], 4, 0),
    (["g/4"], 4, 0),
    (["d/5"], 4, 0),
]

VOICE_2_PATTERN: list[tuple[list[str], int, int | None]] = [
    (["g/4"], 4, 0),
    (["f/4"], 4, 0),
    (["g/4"], 4, 0),
]


EXPECTED_EXACT_TEXT_OUTPUT = (
    "=== Polyphonic Match 1 ===\n"
    "Source: bwv2.6.mei\n"
    "Overall Polyphonic Degree: 1.0\n"
    "Number of Voices: 2\n\n"
    "  Voice 1:\n"
    "    Voice Degree: 1.0\n"
    "    Start: 4.25, End: 5.25\n"
    "      Note 1: ['a#/4'] q start=4.25, end=4.5 id=d1e1272\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 2: ['a/4'] q start=4.5, end=4.75 id=d1e1288\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 3: ['g/4'] q start=4.75, end=5 id=d1e1302\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 4: ['d/5'] q start=5, end=5.25 id=d1e1316\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "\n"
    "  Voice 2:\n"
    "    Voice Degree: 1.0\n"
    "    Start: 4.25, End: 5\n"
    "      Note 1: ['g/4'] q start=4.25, end=4.5 id=d1e1331\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 2: ['f/4'] q start=4.5, end=4.75 id=d1e1345\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 3: ['g/4'] q start=4.75, end=5 id=d1e1363\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "\n"
    "-----------------------------\n\n"
    "=== Polyphonic Match 2 ===\n"
    "Source: bwv2.6.mei\n"
    "Overall Polyphonic Degree: 1.0\n"
    "Number of Voices: 2\n\n"
    "  Voice 1:\n"
    "    Voice Degree: 1.0\n"
    "    Start: 0.25, End: 1.25\n"
    "      Note 1: ['a#/4'] q start=0.25, end=0.5 id=d1e212\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 2: ['a/4'] q start=0.5, end=0.75 id=d1e228\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 3: ['g/4'] q start=0.75, end=1 id=d1e242\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 4: ['d/5'] q start=1, end=1.25 id=d1e256\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "\n"
    "  Voice 2:\n"
    "    Voice Degree: 1.0\n"
    "    Start: 0.25, End: 1\n"
    "      Note 1: ['g/4'] q start=0.25, end=0.5 id=d1e271\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 2: ['f/4'] q start=0.5, end=0.75 id=d1e285\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "      Note 3: ['g/4'] q start=0.75, end=1 id=d1e303\n"
    "        Pitch Degree: 1.0\n"
    "        Duration Degree: 1.0\n"
    "        Sequencing Degree: 1.0\n"
    "        Aggregated Note Degree: 1.0\n"
    "\n"
    "-----------------------------"
)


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


def _build_chords(
    specs: Sequence[tuple[Iterable[str], int, int | None]]
) -> list[Chord]:
    chords: list[Chord] = []
    for pitch_names, duration, dots in specs:
        pitches = [Pitch(name) for name in pitch_names]
        chords.append(Chord(pitches, Duration(duration, dots)))
    return chords


def _create_polyphonic_result(
    driver,
    voices_specs: Sequence[Sequence[tuple[Iterable[str], int, int | None]]],
    *,
    voice_options: Sequence[dict[str, object]] | None = None,
):
    if voice_options is None:
        voice_options = [{} for _ in voices_specs]
    elif len(voice_options) != len(voices_specs):
        raise ValueError("voice_options must match the number of voices")

    fuzzy_queries: list[str] = []
    crisp_queries: list[str] = []

    for specs, options in zip(voices_specs, voice_options):
        chords = _build_chords(specs)

        pitch_distance = float(options.get("pitch_distance", 0.0))
        duration_factor = float(options.get("duration_factor", 1.0))
        duration_gap = float(options.get("duration_gap", 0.0))
        alpha = float(options.get("alpha", 0.0))
        allow_transposition = bool(options.get("allow_transposition", False))
        allow_homothety = bool(options.get("allow_homothety", False))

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

        fuzzy_queries.append(fuzzy_query)
        crisp_queries.append(crisp_query)

    combined_crisp_query = combine_polyphonic_queries(crisp_queries)
    result = run_query(driver, combined_crisp_query)

    return result, fuzzy_queries


def test_polyphonic_exact_matches(neo4j_driver):
    result, fuzzy_queries = _create_polyphonic_result(
        neo4j_driver, [VOICE_1_PATTERN, VOICE_2_PATTERN]
    )

    processed = process_polyphonic_results_to_dict(result, fuzzy_queries)
    assert len(processed) == 2
    assert all(match["source"] == SOURCE_NAME_2 for match in processed)

    text_output = process_polyphonic_results_to_text(result, fuzzy_queries).strip()
    assert text_output == EXPECTED_EXACT_TEXT_OUTPUT.strip()


def test_polyphonic_pitch_tolerance_affects_voice_aggregation(neo4j_driver):
    tolerant_voice_1 = VOICE_1_PATTERN.copy()
    tolerant_voice_1[0] = (["a/4"], 4, 0)

    result, fuzzy_queries = _create_polyphonic_result(
        neo4j_driver,
        [tolerant_voice_1, VOICE_2_PATTERN],
        voice_options=[{"pitch_distance": 2.0}, {}],
    )

    processed = process_polyphonic_results_to_dict(result, fuzzy_queries)
    assert len(processed) == 2

    matches_by_start = {}
    for match in processed:
        voice_starts = tuple(round(voice["start"], 2) for voice in match["voices"])
        matches_by_start[voice_starts] = match

    assert (4.25, 4.25) in matches_by_start
    assert (0.25, 0.25) in matches_by_start

    late_match = matches_by_start[(4.25, 4.25)]
    assert late_match["overall_degree"] == pytest.approx(0.75)

    voice_1 = next(v for v in late_match["voices"] if v["voice_index"] == 1)
    assert voice_1["voice_degree"] == pytest.approx(0.75)
    assert voice_1["notes"][0]["pitch_deg"] == pytest.approx(0.75)
    assert voice_1["notes"][0]["note_deg"] == pytest.approx(0.75)

    for note in voice_1["notes"][1:]:
        assert note["pitch_deg"] == pytest.approx(1.0)
        assert note["note_deg"] == pytest.approx(1.0)

    voice_2 = next(v for v in late_match["voices"] if v["voice_index"] == 2)
    assert voice_2["voice_degree"] == pytest.approx(1.0)
    assert all(note["note_deg"] == pytest.approx(1.0) for note in voice_2["notes"])
