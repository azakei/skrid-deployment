#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Determines the mode of a score based on the provided tonic.
"""

def get_mode_based_on_tonic(notes, tonic: dict):
    '''
    Determines the mode of a score based on the provided tonic.
    '''

    def get_val(note_class, accid):
        '''
        Gets the value of a note, taking into account its accidental.
        '''

        note_map = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}
        val = note_map.get(note_class.lower(), 0)
        if accid == 's': val += 1
        elif accid == 'f': val -= 1
        return val % 12

    note_list = [(r['class'], r['accid']) for r in notes]
    tonic_val = get_val(tonic['class'], tonic['accid'])

    # Insufficient amount of distinct notes to determine the mode
    if len(note_list) != 7:
        mode = f"Unknown ({len(note_list)} notes)"
        return mode

    # Sorts notes and rotate the tonic to the front
    sorted_notes = sorted(note_list, key=lambda x: (get_val(x[0], x[1]) - tonic_val) % 12)

    # Computes successive intervals
    intervals = []
    for i in range(len(sorted_notes)):
        current_note = sorted_notes[i]
        next_note = sorted_notes[(i + 1) % len(sorted_notes)]
        
        val_a = get_val(current_note[0], current_note[1])
        val_b = get_val(next_note[0], next_note[1])
        
        diff = (val_b - val_a) % 12
        intervals.append(diff)

    # Sequential half tone intervals for each greek mode
    mode_profiles = {
        'Ionian'    : [2, 2, 1, 2, 2, 2, 1],
        'Dorian'    : [2, 1, 2, 2, 2, 1, 2],
        'Phrygian'  : [1, 2, 2, 2, 1, 2, 2],
        'Lydian'    : [2, 2, 2, 1, 2, 2, 1],
        'Mixolydian': [2, 2, 1, 2, 2, 1, 2],
        'Aeolian'   : [2, 1, 2, 2, 1, 2, 2],
        'Locrian'   : [1, 2, 2, 1, 2, 2, 2]
    }

    # Identifies the mode
    mode = "Unknown"
    for mode_name, pattern in mode_profiles.items():
        if intervals == pattern:
            mode = mode_name
            break
    return mode