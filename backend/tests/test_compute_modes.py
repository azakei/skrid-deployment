#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Tests for mode computing queries.
"""

##-Imports
#---Project
from skrid_backend.core.compute_modes import get_mode_based_on_tonic

##-Test data
#---Note sets

COMPLETE_SET_ordered = [
    {'class': "C", 'accid': None},
    {'class': "D", 'accid': None},
    {'class': "E", 'accid': None},
    {'class': "F", 'accid': None},
    {'class': "G", 'accid': None},
    {'class': "A", 'accid': None},
    {'class': "B", 'accid': None}
]

COMPLETE_SET_unordered = [
    {'class': "F", 'accid': None},
    {'class': "G", 'accid': None},
    {'class': "A", 'accid': None},
    {'class': "C", 'accid': None},
    {'class': "D", 'accid': None},
    {'class': "B", 'accid': None},
    {'class': "E", 'accid': None}
]

COMPLETE_SET_sharp = [
    {'class': "C", 'accid': "s"},
    {'class': "D", 'accid': "s"},
    {'class': "E", 'accid': "s"},
    {'class': "F", 'accid': "s"},
    {'class': "G", 'accid': "s"},
    {'class': "A", 'accid': "s"},
    {'class': "B", 'accid': "s"}
]

COMPLETE_SET_flat = [
    {'class': "C", 'accid': "f"},
    {'class': "D", 'accid': "f"},
    {'class': "E", 'accid': "f"},
    {'class': "F", 'accid': "f"},
    {'class': "G", 'accid': "f"},
    {'class': "A", 'accid': "f"},
    {'class': "B", 'accid': "f"}
]

COMPLETE_SET_mixed_accidentals = [
    {'class': "C", 'accid': "f"},
    {'class': "D", 'accid': None},
    {'class': "E", 'accid': "f"},
    {'class': "F", 'accid': None},
    {'class': "G", 'accid': "s"},
    {'class': "A", 'accid': "f"},
    {'class': "B", 'accid': "s"}
]

INCOMPLETE_SET_ordered = [
    {'class': "C", 'accid': None},
    {'class': "D", 'accid': None},
    {'class': "E", 'accid': None},
    {'class': "F", 'accid': None},
    {'class': "G", 'accid': None}
]

INCOMPLETE_SET_unordered = [
    {'class': "F", 'accid': None},
    {'class': "G", 'accid': None},
    {'class': "A", 'accid': None},
    {'class': "D", 'accid': None}
]

INCOMPLETE_SET_mixed_accidentals = [
    {'class': "C", 'accid': "f"},
    {'class': "D", 'accid': None},
    {'class': "E", 'accid': "f"},
    {'class': "F", 'accid': None},
    {'class': "G", 'accid': "s"}
]

#---Tonics

C_null = {'class': "C", 'accid': None}
C_sharp = {'class': "C", 'accid': "s"}
C_flat = {'class': "C", 'accid': "f"}

F_null = {'class': "F", 'accid': None}
F_sharp = {'class': "F", 'accid': "s"}
F_flat = {'class': "F", 'accid': "f"}

##-Tests

def test_complete_sets():
    '''
    Tests the `get_mode_based_on_tonic` on the complet sets (7 distinct notes)
    '''

    #Complete sets, C tonic
    assert get_mode_based_on_tonic(COMPLETE_SET_ordered, C_null) == "Ionian"
    assert get_mode_based_on_tonic(COMPLETE_SET_unordered, C_null) == "Ionian"
    assert get_mode_based_on_tonic(COMPLETE_SET_sharp, C_null) == "Locrian"
    assert get_mode_based_on_tonic(COMPLETE_SET_flat, C_null) == "Dorian"
    assert get_mode_based_on_tonic(COMPLETE_SET_mixed_accidentals, C_null) == "Unknown"

    #Complete sets, F# tonic
    assert get_mode_based_on_tonic(COMPLETE_SET_ordered, F_sharp) == "Mixolydian"
    assert get_mode_based_on_tonic(COMPLETE_SET_unordered, F_sharp) == "Mixolydian"
    assert get_mode_based_on_tonic(COMPLETE_SET_sharp, F_sharp) == "Lydian"
    assert get_mode_based_on_tonic(COMPLETE_SET_flat, F_sharp) == "Mixolydian"
    assert get_mode_based_on_tonic(COMPLETE_SET_mixed_accidentals, F_sharp) == "Unknown"

def test_incomplete_sets():
    '''
    Tests the `get_mode_based_on_tonic` on the incomplet sets (less than 7 distinct notes)
    '''

    #Incomplete sets, C tonic
    assert get_mode_based_on_tonic(INCOMPLETE_SET_ordered, C_null) == "Unknown (5 notes)"
    assert get_mode_based_on_tonic(INCOMPLETE_SET_unordered, C_null) == "Unknown (4 notes)"
    assert get_mode_based_on_tonic(INCOMPLETE_SET_mixed_accidentals, C_null) == "Unknown (5 notes)"

    #Incomplete sets, F flat tonic
    assert get_mode_based_on_tonic(INCOMPLETE_SET_ordered, F_flat) == "Unknown (5 notes)"
    assert get_mode_based_on_tonic(INCOMPLETE_SET_unordered, F_flat) == "Unknown (4 notes)"
    assert get_mode_based_on_tonic(INCOMPLETE_SET_mixed_accidentals, F_flat) == "Unknown (5 notes)"