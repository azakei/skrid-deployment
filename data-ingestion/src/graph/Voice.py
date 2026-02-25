#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#--------------------------------
#
# Author            : Lasercata
# Last modification : 2024.07.26
# Version           : v1.0.0
#
#--------------------------------

'''Represent the Voices nodes in the graph'''

##-Imports
from src.graph.Event import Event
from src.graph.utils_graph import make_create_string, make_create_link_string
from src.utils import calculate_note_interval

##-Main
class Voice:
    '''Represent an `Voice` node'''

    n = 1 # Used as a staff counter

    def __init__(self, source: str, id_: str, first_event: Event|None = None):
        '''
        Initate Voice.

        - source      : the name of the source file ;
        - id_         : the mei id of the Voice node ;
        - first_event : the first event of this voice.
        '''

        self.source = source
        self.id_ = id_.replace(' ', '_')
        self.first_event = first_event
        self.possible_scales = []
        self.note_set = set()

        self._calculate_other_values();

    def _calculate_other_values(self):
        '''Calculate the other needed values.'''

        self.inputfile = self.source.replace('.', '_').replace('-', '_').replace('/', '_')
        self.cypher_id = self.id_ + '_' + self.inputfile

        self.staff_number = Voice.n
        Voice.n += 1;

    def set_event(self, e: Event):
        '''
        Sets `e` as the first event for this voice.

        - e : the `Event` to set as first of this voice.
        '''
    
        self.first_event = e

    def is_first_event_set(self) -> bool:
        '''Checks if the first event is set.'''
    
        return self.first_event != None

    def set_mode(self):

        def match_intervals_flexible(observed: list[int], expected: list[int]) -> bool:
            '''
            Try to match `observed` with `expected` (mode profile),
            allowing merges in `expected` to match larger values in `observed`,
            except if `observed` has exactly 7 intervals: then we require a strict match.
            '''
            if len(observed) == 7:
                return observed == expected
            
            i = 0  # index in observed
            j = 0  # index in expected

            while i < len(observed) and j < len(expected):
                if observed[i] == expected[j]:
                    i += 1
                    j += 1
                else:
                    total = expected[j]
                    k = j + 1
                    while k < len(expected) and total < observed[i]:
                        total += expected[k]
                        k += 1
                    if total == observed[i]:
                        # we managed to merge j..k-1 to form observed[i]
                        i += 1
                        j = k
                    else:
                        return False

            # Both sequences must be fully consumed
            return i == len(observed) and j == len(expected)

        mode_profiles = {
            'Ionian'    : [2, 2, 1, 2, 2, 2, 1],
            'Dorian'    : [2, 1, 2, 2, 2, 1, 2],
            'Phrygian'  : [1, 2, 2, 2, 1, 2, 2],
            'Lydian'    : [2, 2, 2, 1, 2, 2, 1],
            'Mixolydian': [2, 2, 1, 2, 2, 1, 2],
            'Aeolian'   : [2, 1, 2, 2, 1, 2, 2],
            'Locrian'   : [1, 2, 2, 1, 2, 2, 2]
        }

        # Sort notes by actual pitch (octave + note class)
        sorted_notes = sorted(self.note_set, key=lambda x: (
            x[2],  # octave
            {'c': 0, 'c#': 1, 'd': 2, 'd#': 3, 'e': 4, 'f': 5, 'f#': 6,
            'g': 7, 'g#': 8, 'a': 9, 'a#': 10, 'b': 11}[x[0] + ('#' if x[1] == 's' else '')]
        ))

        # Compute successive intervals
        intervals = []
        for i in range(len(sorted_notes)):
            a = sorted_notes[i]
            b = sorted_notes[(i + 1) % len(sorted_notes)]
            semitones = calculate_note_interval(a[0], a[1], a[2], b[0], b[1], b[2])
            intervals.append(semitones % 12)

        for mode_name, pattern in mode_profiles.items():
            if match_intervals_flexible(intervals, pattern):
                self.possible_scales.append(mode_name)

    def to_cypher(self, parent_cypher_id: str, top_rhythmic_cypher_id: str) -> str:
        '''
        Returns the CREATE cypher clauses, that creates the Voice node, its child nodes and links (see `Event.to_cypher`),
        and the link from the previous Voice (if it exists).

        Input:
            - parent_cypher_id       : the cypher id of the parent (the `Score`) ;
            - top_rhythmic_cypher_id : the cypher id of the `TopRhythmic`.

        Order of creation :
            - Voice ;
            - Link from parent (Score) to this Voice (:VOICE) ;
            - Link from this Voice to TopRhythmic (:RHYTHMIC) ;
            - Links from this Voice to the first event (:PLAYS and :timeSeries).
        '''

        # Compute scale
        self.set_mode()

        # Create the Voice node
        c = make_create_string(self.cypher_id, 'Voice', self.__dict__)

        # Create the link from parent (Score) to this node (Voice)
        c += '\n' + make_create_link_string(parent_cypher_id, self.cypher_id, 'VOICE')

        # Create the link to TopRhythmic
        c += '\n' + make_create_link_string(self.cypher_id, top_rhythmic_cypher_id, 'RHYTHMIC')

        # Create the links to the first event
        if self.first_event == None:
            raise ValueError('Voice: to_cypher: `self.first_event` was not initialized !')

        c += '\n' + make_create_link_string(self.cypher_id, self.first_event.cypher_id, 'PLAYS')
        c += '\n' + make_create_link_string(self.cypher_id, self.first_event.cypher_id, 'timeSeries')
    
        return c
