#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Tests for statistic queries.
"""

##-Imports
# ---General
import os
import pytest
import json

# ---Project
from skrid_backend.db.neo4j_connection import run_query
from skrid_backend.core.stats import (
    get_exact_pitch_occurences,
    get_rythmic_value_occurences,
    get_note_duration_stats,
    get_first_note_of_measure_occurences,
    get_last_note,
    get_nb_rests,
    get_ambitus,
    has_anacrusis,
    get_nb_measures,
    get_scale,
    get_nb_voices,
    process_melodic_intervals,
    get_diatonic_intervals,
)

##-Test data
# ---Score files
SOURCE_NAME_1 = "10361_Belle_nous_irons_dans_tes_verts_prs.mei"
SOURCE_NAME_2 = "bwv2.6.mei"

# ---Voices
VOICE_1, VOICE_2, VOICE_3, VOICE_4 = 1, 2, 3, 4

##-Driver
@pytest.fixture(scope="module")
def neo4j_driver():
    """
    Fixture driver for tests.
    Must contain exactly two files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei"
        - "bwv2.6.mei"
    """

    neo4j = pytest.importorskip("neo4j", reason="Neo4j driver is required for polyphonic end-to-end tests")

    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "12345678")

    driver = neo4j.GraphDatabase.driver(uri, auth=(user, password))

    try:
        with driver.session() as session:
            records = session.run("MATCH (s:Score ) RETURN s.source AS source")
            sources = [record["source"] for record in records]

    except neo4j.exceptions.Neo4jError:
        driver.close()
        pytest.skip(    "Unable to connect to Neo4j or run validation query. Ensure the"
            " database is online and the connection credentials are correct."
        )

    if (len(sources) != 2
        or SOURCE_NAME_2 not in sources
        or SOURCE_NAME_1 not in sources):
        driver.close()
        pytest.skip(    "Required polyphonic dataset is not loaded. Load the dataset that"
            f" contains the score '{SOURCE_NAME_2}' before running these tests."
        )

    try:
        yield driver
    finally:
        driver.close()

##-Functions

# ---Utils
def sorted_json(data):
    """
    Génère une liste de strings JSON où les clés sont triées.
    Utile pour la comparaison de listes dont l'ordre n'importe pas.
    """
    return sorted([json.dumps(d, sort_keys=True) for d in data])


# ---Tests
def test_has_anacrusis(neo4j_driver):
    """
    Tests the `has_anacrusis` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei"
        - "bwv2.6.mei"
    """

    result_s1 = dict(has_anacrusis(neo4j_driver, SOURCE_NAME_1)[0])
    assert result_s1["has_anacrusis"] == True

    result_s2 = dict(has_anacrusis(neo4j_driver, SOURCE_NAME_2)[0])
    assert result_s2["has_anacrusis"] == True

def test_get_scale(neo4j_driver):
    """
    Tests the `get_scale` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei"
        - "bwv2.6.mei"
    """

    result_s1 = get_scale(neo4j_driver, SOURCE_NAME_1)
    assert result_s1 == {"scale": "Majeure"}

    result_s2 = get_scale(neo4j_driver, SOURCE_NAME_2)
    assert result_s2 == {"scale": "Majeure"}

def test_get_nb_voices(neo4j_driver):
    """
    Tests the `get_nb_voices` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei"
        - "bwv2.6.mei"
    """

    result_s1 = get_nb_voices(neo4j_driver, SOURCE_NAME_1)
    assert result_s1 == [{"nb_voices": 1}]

    result_s2 = get_nb_voices(neo4j_driver, SOURCE_NAME_2)
    assert result_s2 == [{"nb_voices": 4}]

def test_get_ambitus(neo4j_driver):
    """
    Tests the `get_ambitus` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei": voice 1
        - "bwv2.6.mei": voices 1, 2, 3, 4
    """

    result_s1v1 = get_ambitus(neo4j_driver, SOURCE_NAME_1, VOICE_1)
    assert sorted_json(result_s1v1) == sorted_json([{"lowest_note": {"octave": 4, "accid": "n", "class": "g"},
             "highest_note": {"octave": 5, "accid": "n", "class": "e"}}])

    result_s2v1 = get_ambitus(neo4j_driver, SOURCE_NAME_2, VOICE_1)
    assert sorted_json(result_s2v1) == sorted_json([{"lowest_note": {"octave": 4, "accid": "n", "class": "d"},
             "highest_note": {"octave": 5, "accid": "n", "class": "d"}}])

    result_s2v2 = get_ambitus(neo4j_driver, SOURCE_NAME_2, VOICE_2)
    assert sorted_json(result_s2v2) == sorted_json([{"lowest_note": {"octave": 3, "accid": "s", "class": "a"},
             "highest_note": {"octave": 4, "accid": "s", "class": "a"}}])

    result_s2v3 = get_ambitus(neo4j_driver, SOURCE_NAME_2, VOICE_3)
    assert sorted_json(result_s2v3) == sorted_json([{"lowest_note": {"octave": 3, "accid": "n", "class": "e"},
             "highest_note": {"octave": 4, "accid": "n", "class": "g"}}])

    result_s2v4 = get_ambitus(neo4j_driver, SOURCE_NAME_2, VOICE_4)
    assert sorted_json(result_s2v4) == sorted_json([{"lowest_note": {"octave": 2, "accid": "n", "class": "g"},
             "highest_note": {"octave": 3, "accid": "s", "class": "a"}}])

def test_get_last_note(neo4j_driver):
    """
    Tests the `get_last_note` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei": voice 1
        - "bwv2.6.mei": voices 1, 2, 3, 4
    """

    result_s1v1 = get_last_note(neo4j_driver, SOURCE_NAME_1, VOICE_1)
    assert sorted_json(result_s1v1) == sorted_json([{"last_note": {"octave": 4, "accid": "n", "class": "g"}}])

    result_s2v1 = get_last_note(neo4j_driver, SOURCE_NAME_2, VOICE_1)
    assert sorted_json(result_s2v1) == sorted_json([{"last_note": {"octave": 4, "accid": "n", "class": "a"}}])

    result_s2v2 = get_last_note(neo4j_driver, SOURCE_NAME_2, VOICE_2)
    assert sorted_json(result_s2v2) == sorted_json([{"last_note": {"octave": 4, "accid": "n", "class": "d"}}])

    result_s2v3 = get_last_note(neo4j_driver, SOURCE_NAME_2, VOICE_3)
    assert sorted_json(result_s2v3) == sorted_json([{"last_note": {"octave": 3, "accid": "s", "class": "f"}}])

    result_s2v4 = get_last_note(neo4j_driver, SOURCE_NAME_2, VOICE_4)
    assert sorted_json(result_s2v4) == sorted_json([{"last_note": {"octave": 3, "accid": "n", "class": "d"}}])

def test_get_exact_pitch_occurences(neo4j_driver):
    """
    Tests the `get_exact_pitch_occurences` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei": voice 1
        - "bwv2.6.mei": voices 1, 2, 3, 4
    """

    result_s1v1 = get_exact_pitch_occurences(neo4j_driver, SOURCE_NAME_1, VOICE_1)
    assert sorted_json(result_s1v1) == sorted_json([
            {"note": {"octave": 4, "accid": "n", "class": "a"}, "nb_occurences": 21},
            {"note": {"octave": 4, "accid": "n", "class": "b"}, "nb_occurences": 19},
            {"note": {"octave": 5, "accid": "n", "class": "c"}, "nb_occurences": 14},
            {"note": {"octave": 5, "accid": "n", "class": "d"}, "nb_occurences": 22},
            {"note": {"octave": 5, "accid": "n", "class": "e"}, "nb_occurences": 3},
            {"note": {"octave": 4, "accid": "n", "class": "g"}, "nb_occurences": 14}])

    result_s2v1 = get_exact_pitch_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_1)
    assert sorted_json(result_s2v1) == sorted_json([
            {"note": {"octave": 4, "accid": "n", "class": "a"}, "nb_occurences": 16},
            {"note": {"octave": 4, "accid": "s", "class": "a"}, "nb_occurences": 12},
            {"note": {"octave": 5, "accid": "n", "class": "c"}, "nb_occurences": 8},
            {"note": {"octave": 5, "accid": "n", "class": "d"}, "nb_occurences": 6},
            {"note": {"octave": 4, "accid": "n", "class": "d"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "n", "class": "e"}, "nb_occurences": 2},
            {"note": {"octave": 4, "accid": "n", "class": "f"}, "nb_occurences": 3},
            {"note": {"octave": 4, "accid": "s", "class": "f"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "n", "class": "g"}, "nb_occurences": 12}])

    result_s2v2 = get_exact_pitch_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_2)
    assert sorted_json(result_s2v2) == sorted_json([
            {"note": {"octave": 4, "accid": "s", "class": "a"}, "nb_occurences": 2},
            {"note": {"octave": 4, "accid": "n", "class": "a"}, "nb_occurences": 2},
            {"note": {"octave": 3, "accid": "s", "class": "a"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "s", "class": "c"}, "nb_occurences": 5},
            {"note": {"octave": 4, "accid": "n", "class": "c"}, "nb_occurences": 3},
            {"note": {"octave": 4, "accid": "n", "class": "d"}, "nb_occurences": 24},
            {"note": {"octave": 4, "accid": "s", "class": "d"}, "nb_occurences": 3},
            {"note": {"octave": 4, "accid": "n", "class": "e"}, "nb_occurences": 2},
            {"note": {"octave": 4, "accid": "s", "class": "f"}, "nb_occurences": 8},
            {"note": {"octave": 4, "accid": "n", "class": "f"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "n", "class": "g"}, "nb_occurences": 8},
            {"note": {"octave": 4, "accid": "s", "class": "g"}, "nb_occurences": 2}])

    result_s2v3 = get_exact_pitch_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_3)
    assert sorted_json(result_s2v3) == sorted_json([
            {"note": {"octave": 3, "accid": "s", "class": "a"}, "nb_occurences": 7},
            {"note": {"octave": 3, "accid": "n", "class": "a"}, "nb_occurences": 13},
            {"note": {"octave": 4, "accid": "n", "class": "c"}, "nb_occurences": 7},
            {"note": {"octave": 4, "accid": "s", "class": "c"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "n", "class": "d"}, "nb_occurences": 15},
            {"note": {"octave": 4, "accid": "s", "class": "d"}, "nb_occurences": 2},
            {"note": {"octave": 4, "accid": "n", "class": "e"}, "nb_occurences": 2},
            {"note": {"octave": 3, "accid": "n", "class": "e"}, "nb_occurences": 1},
            {"note": {"octave": 3, "accid": "s", "class": "f"}, "nb_occurences": 4},
            {"note": {"octave": 3, "accid": "n", "class": "f"}, "nb_occurences": 2},
            {"note": {"octave": 4, "accid": "n", "class": "g"}, "nb_occurences": 2},
            {"note": {"octave": 3, "accid": "n", "class": "g"}, "nb_occurences": 11}])

    result_s2v4 = get_exact_pitch_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_4)
    assert sorted_json(result_s2v4) == sorted_json([
            {"note": {"octave": 3, "accid": "n", "class": "a"}, "nb_occurences": 5},
            {"note": {"octave": 3, "accid": "s", "class": "a"}, "nb_occurences": 2},
            {"note": {"octave": 2, "accid": "s", "class": "a"}, "nb_occurences": 2},
            {"note": {"octave": 2, "accid": "n", "class": "a"}, "nb_occurences": 2},
            {"note": {"octave": 2, "accid": "n", "class": "b"}, "nb_occurences": 1},
            {"note": {"octave": 3, "accid": "n", "class": "c"}, "nb_occurences": 7},
            {"note": {"octave": 3, "accid": "s", "class": "c"}, "nb_occurences": 3},
            {"note": {"octave": 3, "accid": "n", "class": "d"}, "nb_occurences": 16},
            {"note": {"octave": 3, "accid": "s", "class": "d"}, "nb_occurences": 3},
            {"note": {"octave": 3, "accid": "n", "class": "e"}, "nb_occurences": 4},
            {"note": {"octave": 3, "accid": "s", "class": "f"}, "nb_occurences": 5},
            {"note": {"octave": 3, "accid": "n", "class": "f"}, "nb_occurences": 3},
            {"note": {"octave": 3, "accid": "n", "class": "g"}, "nb_occurences": 12},
            {"note": {"octave": 2, "accid": "n", "class": "g"}, "nb_occurences": 4}])

def test_get_first_note_of_measure_occurences(neo4j_driver):
    """
    Tests the `get_first_note_of_measure_occurences` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei": voice 1
        - "bwv2.6.mei": voices 1, 2, 3, 4
    """

    result_s1v1 = get_first_note_of_measure_occurences(neo4j_driver, SOURCE_NAME_1, VOICE_1)
    assert sorted_json(result_s1v1) == sorted_json( [{'note': {'octave': 4, 'accid': 'n', 'class': 'a'}, 'nb_occurences': 1}, {'note': {'octave': 4, 'accid': 'n', 'class': 'b'}, 'nb_occurences': 1}, {'note': {'octave': 5, 'accid': 'n', 'class': 'c'}, 'nb_occurences': 1}, {'note': {'octave': 5, 'accid': 'n', 'class': 'd'}, 'nb_occurences': 3}, {'note': {'octave': 4, 'accid': 'n', 'class': 'g'}, 'nb_occurences': 4}] )

    result_s2v1 = get_first_note_of_measure_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_1)
    assert sorted_json(result_s2v1) == sorted_json([
            {"note": {"octave": 4, "accid": "s", "class": "a"}, "nb_occurences": 6},
            {"note": {"octave": 4, "accid": "n", "class": "a"}, "nb_occurences": 3},
            {"note": {"octave": 5, "accid": "n", "class": "d"}, "nb_occurences": 3},
            {"note": {"octave": 4, "accid": "n", "class": "f"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "n", "class": "g"}, "nb_occurences": 2},
            {"note": {"octave": 5, "accid": "n", "class": "c"}, "nb_occurences": 1}])

    result_s2v2 = get_first_note_of_measure_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_2)
    assert sorted_json(result_s2v2) == sorted_json([
            {"note": {"octave": 3, "accid": "s", "class": "a"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "s", "class": "d"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "s", "class": "f"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "n", "class": "g"}, "nb_occurences": 4},
            {"note": {"octave": 4, "accid": "n", "class": "a"}, "nb_occurences": 2},
            {"note": {"octave": 4, "accid": "n", "class": "d"}, "nb_occurences": 6},
            {"note": {"octave": 4, "accid": "n", "class": "e"}, "nb_occurences": 1}])

    result_s2v3 = get_first_note_of_measure_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_3)
    assert sorted_json(result_s2v3) == sorted_json([
            {"note": {"octave": 4, "accid": "n", "class": "e"}, "nb_occurences": 2},
            {"note": {"octave": 3, "accid": "s", "class": "f"}, "nb_occurences": 1},
            {"note": {"octave": 4, "accid": "n", "class": "d"}, "nb_occurences": 5},
            {"note": {"octave": 3, "accid": "n", "class": "g"}, "nb_occurences": 5},
            {"note": {"octave": 3, "accid": "n", "class": "a"}, "nb_occurences": 3}])

    result_s2v4 = get_first_note_of_measure_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_4)
    assert sorted_json(result_s2v4) == sorted_json([
            {"note": {"octave": 2, "accid": "s", "class": "a"}, "nb_occurences": 1},
            {"note": {"octave": 3, "accid": "s", "class": "c"}, "nb_occurences": 3},
            {"note": {"octave": 3, "accid": "s", "class": "d"}, "nb_occurences": 1},
            {"note": {"octave": 3, "accid": "s", "class": "f"}, "nb_occurences": 3},
            {"note": {"octave": 3, "accid": "n", "class": "d"}, "nb_occurences": 3},
            {"note": {"octave": 3, "accid": "n", "class": "g"}, "nb_occurences": 4},
            {"note": {"octave": 3, "accid": "n", "class": "c"}, "nb_occurences": 1}])

def test_get_rythmic_value_occurences(neo4j_driver):
    """
    Tests the `get_rythmic_value_occurences` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei": voice 1
        - "bwv2.6.mei": voices 1, 2, 3, 4
    """

    result_s1v1 = get_rythmic_value_occurences(neo4j_driver, SOURCE_NAME_1, VOICE_1)
    assert sorted_json(result_s1v1) == sorted_json([
            {"value": "Quadruple croche", "nb_occurences": 42},
            {"value": "Triple croche", "nb_occurences": 39},
            {"value": "Double croche", "nb_occurences": 12}])

    result_s2v1 = get_rythmic_value_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_1)
    assert sorted_json(result_s2v1) == sorted_json([
            {"value": "Double croche", "nb_occurences": 51},
            {"value": "Triple croche", "nb_occurences": 8},
            {"value": "Croche pointée", "nb_occurences": 1},
            {"value": "Croche", "nb_occurences": 1}])

    result_s2v2 = get_rythmic_value_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_2)
    assert sorted_json(result_s2v2) == sorted_json([
            {"value": "Double croche", "nb_occurences": 48},
            {"value": "Triple croche", "nb_occurences": 10},
            {"value": "Croche", "nb_occurences": 2},
            {"value": "Croche pointée", "nb_occurences": 1}])

    result_s2v3 = get_rythmic_value_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_3)
    assert sorted_json(result_s2v3) == sorted_json([
            {"value": "Double croche", "nb_occurences": 47},
            {"value": "Triple croche", "nb_occurences": 14},
            {"value": "Quadruple croche", "nb_occurences": 4},
            {"value": "Croche pointée", "nb_occurences": 1},
            {"value": "Croche", "nb_occurences": 1}])

    result_s2v4 = get_rythmic_value_occurences(neo4j_driver, SOURCE_NAME_2, VOICE_4)
    assert sorted_json(result_s2v4) == sorted_json([
            {"value": "Double croche", "nb_occurences": 43},
            {"value": "Triple croche", "nb_occurences": 24},
            {"value": "Croche pointée", "nb_occurences": 1},
            {"value": "Croche", "nb_occurences": 1}])

def test_get_note_duration_stats(neo4j_driver):
    """
    Tests the `get_note_duration_stats` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei": voice 1
        - "bwv2.6.mei": voices 1, 2, 3, 4
    """

    result_s1v1 = get_note_duration_stats(neo4j_driver, SOURCE_NAME_1, VOICE_1)
    assert sorted_json(result_s1v1) == sorted_json([
            {
                "note": {"octave": 4, "accid": "n", "class": "a"},
                "total_duration": 2.75,
                "note_duration_percentage": 24.44,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "b"},
                "total_duration": 2.0,
                "note_duration_percentage": 17.78,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 5, "accid": "n", "class": "c"},
                "total_duration": 1.1875,
                "note_duration_percentage": 10.56,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 5, "accid": "n", "class": "d"},
                "total_duration": 2.4375,
                "note_duration_percentage": 21.67,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 5, "accid": "n", "class": "e"},
                "total_duration": 0.1875,
                "note_duration_percentage": 1.67,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "g"},
                "total_duration": 1.9375,
                "note_duration_percentage": 17.22,
                "chord_time_percentage": 0.0,
            },
        ])

    result_s2v1 = get_note_duration_stats(neo4j_driver, SOURCE_NAME_2, VOICE_1)
    assert sorted_json(result_s2v1) == sorted_json([
            {
                "note": {"octave": 4, "accid": "n", "class": "a"},
                "total_duration": 4.625,
                "note_duration_percentage": 31.36,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "s", "class": "a"},
                "total_duration": 3.0,
                "note_duration_percentage": 20.34,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 5, "accid": "n", "class": "c"},
                "total_duration": 1.75,
                "note_duration_percentage": 11.86,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "d"},
                "total_duration": 0.125,
                "note_duration_percentage": 0.85,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 5, "accid": "n", "class": "d"},
                "total_duration": 1.25,
                "note_duration_percentage": 8.47,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "e"},
                "total_duration": 0.375,
                "note_duration_percentage": 2.54,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "f"},
                "total_duration": 0.75,
                "note_duration_percentage": 5.08,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "s", "class": "f"},
                "total_duration": 0.25,
                "note_duration_percentage": 1.69,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "g"},
                "total_duration": 2.875,
                "note_duration_percentage": 19.49,
                "chord_time_percentage": 0.0,
            },
        ])

    result_s2v2 = get_note_duration_stats(neo4j_driver, SOURCE_NAME_2, VOICE_2)
    assert sorted_json(result_s2v2) == sorted_json([
            {
                "note": {"octave": 3, "accid": "s", "class": "a"},
                "total_duration": 0.125,
                "note_duration_percentage": 0.85,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "a"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "s", "class": "a"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "c"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "s", "class": "c"},
                "total_duration": 1.0,
                "note_duration_percentage": 6.78,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "d"},
                "total_duration": 6.5,
                "note_duration_percentage": 44.07,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "s", "class": "d"},
                "total_duration": 0.625,
                "note_duration_percentage": 4.24,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "e"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "f"},
                "total_duration": 0.25,
                "note_duration_percentage": 1.69,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "s", "class": "f"},
                "total_duration": 2.0,
                "note_duration_percentage": 13.56,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "g"},
                "total_duration": 2.0,
                "note_duration_percentage": 13.56,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "s", "class": "g"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
        ])

    result_s2v3 = get_note_duration_stats(neo4j_driver, SOURCE_NAME_2, VOICE_3)
    assert sorted_json(result_s2v3) == sorted_json([
            {
                "note": {"octave": 3, "accid": "n", "class": "a"},
                "total_duration": 2.75,
                "note_duration_percentage": 18.64,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "s", "class": "a"},
                "total_duration": 1.75,
                "note_duration_percentage": 11.86,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "c"},
                "total_duration": 1.125,
                "note_duration_percentage": 7.63,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "s", "class": "c"},
                "total_duration": 0.25,
                "note_duration_percentage": 1.69,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "d"},
                "total_duration": 3.5,
                "note_duration_percentage": 23.73,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "s", "class": "d"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "n", "class": "e"},
                "total_duration": 0.25,
                "note_duration_percentage": 1.69,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "e"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "n", "class": "f"},
                "total_duration": 0.25,
                "note_duration_percentage": 1.69,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "s", "class": "f"},
                "total_duration": 1.125,
                "note_duration_percentage": 7.63,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "n", "class": "g"},
                "total_duration": 2.5,
                "note_duration_percentage": 16.95,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 4, "accid": "n", "class": "g"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
        ])

    result_s2v4 = get_note_duration_stats(neo4j_driver, SOURCE_NAME_2, VOICE_4)
    assert sorted_json(result_s2v4) == sorted_json([
            {
                "note": {"octave": 2, "accid": "n", "class": "a"},
                "total_duration": 0.75,
                "note_duration_percentage": 5.08,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 2, "accid": "s", "class": "a"},
                "total_duration": 0.375,
                "note_duration_percentage": 2.54,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "n", "class": "a"},
                "total_duration": 0.875,
                "note_duration_percentage": 5.93,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "s", "class": "a"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 2, "accid": "n", "class": "b"},
                "total_duration": 0.125,
                "note_duration_percentage": 0.85,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "n", "class": "c"},
                "total_duration": 1.25,
                "note_duration_percentage": 8.47,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "s", "class": "c"},
                "total_duration": 0.75,
                "note_duration_percentage": 5.08,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "n", "class": "d"},
                "total_duration": 4.0,
                "note_duration_percentage": 27.12,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "s", "class": "d"},
                "total_duration": 0.5,
                "note_duration_percentage": 3.39,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "n", "class": "e"},
                "total_duration": 0.75,
                "note_duration_percentage": 5.08,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "n", "class": "f"},
                "total_duration": 0.375,
                "note_duration_percentage": 2.54,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "s", "class": "f"},
                "total_duration": 1.25,
                "note_duration_percentage": 8.47,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 2, "accid": "n", "class": "g"},
                "total_duration": 1.0,
                "note_duration_percentage": 6.78,
                "chord_time_percentage": 0.0,
            },
            {
                "note": {"octave": 3, "accid": "n", "class": "g"},
                "total_duration": 2.5,
                "note_duration_percentage": 16.95,
                "chord_time_percentage": 0.0,
            },
        ])

def test_process_melodic_intervals(neo4j_driver):
    '''
    Tests the `process_melodic_intervals` function on some test_data.
    '''

    # Jeu de données de test simulant le retour de Neo4j
    test_data_A = [
        # 1. Une note simple (Do4)
        {"start": 0, "notes": [{"octave": 4, "class": "c", "frequency": 261.6, "name": "C4", "halfTonesFromA4": -9}]},
        # 2. Une Tierce Majeure au dessus (Mi4)
        {"start": 1, "notes": [{"octave": 4, "class": "e", "frequency": 329.6, "name": "E4", "halfTonesFromA4": -5}]},
        # 3. Un silence >> Doit provoquer une cassure
        {"start": 2, "type": "rest", "notes": []},
        # 4. Une note après le silence (Sol4) >> Pas d'intervalle avec Mi4 !
        {"start": 3, "notes": [{"octave": 4, "class": "g", "frequency": 392.0, "name": "G4", "halfTonesFromA4": -2}]},
        # 5. Un accord (Do5 + Mi5) -> On doit prendre le sommet (Mi5) pour calculer l'intervalle avec Sol4
        {"start": 4, "notes": [
            {"octave": 5, "class": "c", "frequency": 523.2, "name": "C5", "halfTonesFromA4": 3},
            {"octave": 5, "class": "e", "frequency": 659.2, "name": "E5", "halfTonesFromA4": 7}
        ]}
    ]
    test_data_B = [
        {"start": 0, "notes": [{"octave": 4, "class": "c", "frequency": 261.6, "name": "C4", "halfTonesFromA4": -9}]},
        {"start": 1, "notes": [{"octave": 5, "class": "c", "frequency": 523.25, "name": "C5", "halfTonesFromA4": 3}]}
    ]

    # Exécution du test
    result_A = process_melodic_intervals(test_data_A)
    result_B = process_melodic_intervals(test_data_B)

    assert result_A == [
        {'from': 'C4', 'interval': 'Tierce majeure', 'to': 'E4', 'type': 'Consonant'},
        {'from': 'G4', 'interval': 'Sixte majeure', 'to': 'E5', 'type': 'Consonant'}
    ]
    assert result_B == [{'from': 'C4', 'interval': 'Octave juste', 'to': 'C5', 'type': 'Consonant'}]

def test_get_diatonic_intervals(neo4j_driver):
    """
    Tests the `get_diatonic_intervals` function on the test files:
        - "10361_Belle_nous_irons_dans_tes_verts_prs.mei": voice 1
        - "bwv2.6.mei": voices 1, 2, 3, 4
    """

    result_s1v1 = get_diatonic_intervals(neo4j_driver, SOURCE_NAME_1, VOICE_1)
    assert result_s1v1 == [
        {"value": "Seconde majeure (Dissonant)", "nb_occurences": 52},
        {"value": "Seconde mineure (Dissonant)", "nb_occurences": 14},
        {"value": "Unisson juste (Consonant)", "nb_occurences": 11},
        {"value": "Tierce majeure (Consonant)", "nb_occurences": 5},
        {"value": "Quarte juste (Consonant)", "nb_occurences": 3},
        {"value": "Tierce mineure (Consonant)", "nb_occurences": 2},
        {"value": "Quinte juste (Consonant)", "nb_occurences": 1}]

    result_s2v1 = get_diatonic_intervals(neo4j_driver, SOURCE_NAME_2, VOICE_1)
    assert result_s2v1 == [
        {"value": "Seconde majeure (Dissonant)", "nb_occurences": 18},
        {"value": "Unisson augmenté (Dissonant)", "nb_occurences": 14},
        {"value": "Tierce diminuée (Dissonant)", "nb_occurences": 8},
        {"value": "Unisson juste (Consonant)", "nb_occurences": 5},
        {"value": "Seconde mineure (Dissonant)", "nb_occurences": 4},
        {"value": "Quinte juste (Consonant)", "nb_occurences": 3},
        {"value": "Tierce mineure (Consonant)", "nb_occurences": 2},
        {"value": "Quarte juste (Consonant)", "nb_occurences": 2},
        {"value": "Tierce majeure (Consonant)", "nb_occurences": 2},
        {"value": "Seconde augmentée (Dissonant)", "nb_occurences": 1},
        {"value": "Quarte diminuée (Dissonant)", "nb_occurences": 1}]

    result_s2v2 = get_diatonic_intervals(neo4j_driver, SOURCE_NAME_2, VOICE_2)
    assert result_s2v2 == [
        {"value": "Seconde mineure (Dissonant)", "nb_occurences": 18},
        {"value": "Unisson juste (Consonant)", "nb_occurences": 13},
        {"value": "Seconde majeure (Dissonant)", "nb_occurences": 12},
        {"value": "Unisson augmenté (Dissonant)", "nb_occurences": 8},
        {"value": "Tierce diminuée (Dissonant)", "nb_occurences": 4},
        {"value": "Seconde augmentée (Dissonant)", "nb_occurences": 2},
        {"value": "Quarte juste (Consonant)", "nb_occurences": 2},
        {"value": "Tierce majeure (Consonant)", "nb_occurences": 1}]

    result_s2v3 = get_diatonic_intervals(neo4j_driver, SOURCE_NAME_2, VOICE_3)
    assert result_s2v3 == [
        {"value": "Seconde majeure (Dissonant)", "nb_occurences": 18},
        {"value": "Unisson juste (Consonant)", "nb_occurences": 16},
        {"value": "Seconde mineure (Dissonant)", "nb_occurences": 8},
        {"value": "Unisson augmenté (Dissonant)", "nb_occurences": 7},
        {"value": "Quarte juste (Consonant)", "nb_occurences": 6},
        {"value": "Tierce mineure (Consonant)", "nb_occurences": 5},
        {"value": "Tierce diminuée (Dissonant)", "nb_occurences": 4},
        {"value": "Quarte diminuée (Dissonant)", "nb_occurences": 1},
        {"value": "Tierce majeure (Consonant)", "nb_occurences": 1}]

    result_s2v4 = get_diatonic_intervals(neo4j_driver, SOURCE_NAME_2, VOICE_4)
    assert result_s2v4 == [
        {"value": "Seconde majeure (Dissonant)", "nb_occurences": 20},
        {"value": "Seconde mineure (Dissonant)", "nb_occurences": 15},
        {"value": "Unisson augmenté (Dissonant)", "nb_occurences": 11},
        {"value": "Quarte juste (Consonant)", "nb_occurences": 9},
        {"value": "Quinte juste (Consonant)", "nb_occurences": 5},
        {"value": "Tierce diminuée (Dissonant)", "nb_occurences": 5},
        {"value": "Octave juste (Consonant)", "nb_occurences": 2},
        {"value": "Quinte diminuée (Dissonant)", "nb_occurences": 1}]
