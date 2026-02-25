#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Retrieves statistics for a given score stored in a Neo4j database.
"""

##-Imports
#---General
import os

#---Project
from skrid_backend.db.neo4j_connection import connect_to_neo4j, run_query

##-Functions
def has_anacrusis(driver, source: str):
    '''
    Checks if the score begins with an anacrusis (pickup measure).
    Logic: Compares the duration of the 1st measure with that of the 2nd measure.
    '''

    query = """
        MATCH (t:TopRhythmic)-->(m1:Measure)-->(e1:Event), (t:TopRhythmic)-->(m2:Measure)-->(e2:Event)
        WHERE t.source = $source AND m1.number = 1 AND m2.number = 2
        WITH MAX(e1.end) AS length_1, MAX(e2.end)-MAX(e1.end) AS length_2
        RETURN length_1 <> length_2 AS has_anacrusis
    """
    with driver.session() as session:
        return session.run(query, source=source).data()

def get_nb_measures(driver, source: str):
    '''
    Returns the number of measures in the score.
    '''

    query = "MATCH (m:Measure) WHERE m.source = $source RETURN max(m.number) AS nb_measures"
    with driver.session() as session:
        return session.run(query, source=source).data()

def get_scale(driver, source: str):
    '''
    Determines the scale (Major vs. Minor) of a score based on the Cycle of fifths.
    Checks if sharps or flats follow a continuous, standard order starting from 'F' or 'B'.
    '''

    query = """
        MATCH (e:Event)-->(f:Fact)
        WHERE e.source = $source AND e.type = "note"
        WITH f.class AS note, coalesce(f.accid_ges, f.accid, 'n') AS accid
        WITH note, accid, COUNT(*) AS count
        ORDER BY note ASC, count DESC
        WITH note, collect(accid)[0] AS main_accid
        RETURN note, main_accid
    """
    with driver.session() as session:
        results = session.run(query, source=source).data()

    cycle = ['f', 'c', 'g', 'd', 'a', 'e', 'b']
    data = {res['note'].lower(): res['main_accid'] for res in results}
    full_scale = [data.get(n, "0") for n in cycle]

    def is_continuous(lst, target):
        indices = [i for i, val in enumerate(lst) if val == target]
        if not indices: return True
        return indices[0] == 0 and all(indices[i+1] - indices[i] == 1 for i in range(len(indices)-1))

    # Logique : Dièses dans l'ordre (FCGDAEB) et Bémols dans l'ordre inverse (BEADGCF)
    is_major = is_continuous(full_scale, 's') and is_continuous(full_scale[::-1], 'f')
    return {'scale': "Majeure" if is_major else "Mineure"}

def get_nb_voices(driver, source: str):
    '''
    Determines the number of non-empty (at least one played note) voices in the score.
    '''

    query = "MATCH (e:Event) WHERE e.source=$source AND e.type='note' RETURN max(e.voice_nb) AS nb_voices"
    with driver.session() as session:
        return session.run(query, source=source).data()

def get_ambitus(driver, source: str, voice_nb: int):
    '''
    Determines the total range (ambitus) of a voice by finding the lowest and highest frequencies.
    '''

    query = f"""
        MATCH (e:Event)-->(f:Fact)
        WHERE e.source = $source AND e.voice_nb = $voice_nb AND e.type="note"
        WITH f ORDER BY f.frequency
        WITH COLLECT({{class: f.class, octave: f.octave, accid: coalesce(f.accid_ges, f.accid, 'n')}}) AS notes
        RETURN notes[0] AS lowest_note, notes[-1] AS highest_note
    """
    with driver.session() as session:
        return session.run(query, source=source, voice_nb=voice_nb).data()

def get_last_note(driver, source: str, voice_nb: int):
    '''Returns the final note played in the specified voice of the score.'''

    query = f"""
        MATCH (e:Event)-->(f:Fact)
        WHERE e.source = $source AND e.voice_nb = $voice_nb AND e.type="note"
        WITH f ORDER BY e.start
        WITH COLLECT({{class: f.class, octave: f.octave, accid: coalesce(f.accid_ges, f.accid, 'n')}}) AS notes 
        RETURN notes[-1] AS last_note
    """
    with driver.session() as session:
        return session.run(query, source=source, voice_nb=voice_nb).data()

def get_nb_rests(driver, source: str, voice_nb: int):
    '''
    Returns the number of rests in the score.
    '''

    query = "MATCH (e:Event) WHERE e.source=$source AND e.voice_nb=$voice_nb AND e.type='rest' RETURN COUNT(*) as nb_rests"
    with driver.session() as session:
        return session.run(query, source=source, voice_nb=voice_nb).data()

def get_exact_pitch_occurences(driver, source: str, voice_nb: int):
    '''
    Queries the database to determine the number of times each exact pitch appears.
    Takes into account the full pitch (class, octave, and accid).

    In:
        - driver: DB driver connection
        - source: a source to identify one score (the mei file name)
        - voice_nb: the voice in which the calculation is made
    Out:
        a list of dictionaries containing the note details and their occurrence count
    '''

    query = f"""
        MATCH (e:Event)-->(f:Fact)
        WHERE e.source = $source AND e.voice_nb = $voice_nb AND e.type = "note"
        WITH f.type AS type, f.class AS class, f.octave AS octave, 
             coalesce(f.accid_ges, f.accid, 'n') AS accid, f.frequency AS freq
        ORDER BY class, freq
        RETURN {{class: class, octave: octave, accid: accid}} AS note, COUNT(*) AS nb_occurences
    """
    with driver.session() as session:
        return session.run(query, source=source, voice_nb=voice_nb).data()

def get_first_note_of_measure_occurences(driver, source: str, voice_nb: int):
    '''
    Identifies which note (or rest) typically starts a measure for a given voice.
    Useful for determining downbeat patterns or melodic habits.
    '''

    query = f"""
        MATCH (m:Measure)-->(e1:Event)
        WHERE m.source = $source AND e1.voice_nb = $voice_nb
        WITH m, MIN(e1.start) AS first_start
        MATCH (m)-->(e2:Event)-->(f:Fact) 
        WHERE e2.start = first_start AND e2.voice_nb = $voice_nb AND e2.type="note"
        WITH {{class: f.class, octave: f.octave, accid: coalesce(f.accid_ges, f.accid, 'n')}} AS note, f.frequency AS freq
        ORDER BY note.class, freq
        RETURN note, COUNT(*) AS nb_occurences
    """
    with driver.session() as session:
        return session.run(query, source=source, voice_nb=voice_nb).data()

def get_rythmic_value_occurences(driver, source: str, voice_nb: int):
    '''
    Calculates the frequency of rhythmic values (durations) used in a specific voice.
    Maps numeric durations to traditional musical names.

    In:
        - driver: DB driver connection
        - source: a source to identify one score (the mei file name)
        - voice_nb: the voice in which the calculation is made
    Out:
        a list of dictionaries: {'value': str, 'nb_occurences': int}
    '''

    query = """
        MATCH (e:Event)
        WHERE e.source = $source AND e.type = "note" AND e.voice_nb = $voice_nb
        WITH
            e.duration AS duration,
            CASE e.duration
                // regular
                WHEN 8 THEN "Carrée"
                WHEN 4 THEN "Ronde"
                WHEN 2 THEN "Blanche"
                WHEN 1 THEN "Noire"
                WHEN 0.5 THEN "Croche"
                WHEN 0.25 THEN "Double croche"
                WHEN 0.125 THEN "Triple croche"
                WHEN 0.0625 THEN "Quadruple croche"
                // dotted
                WHEN 12 THEN "Carrée pointé"
                WHEN 6 THEN "Ronde pointée"
                WHEN 3 THEN "Blanche pointée"
                WHEN 1.5 THEN "Noire pointée"
                WHEN 0.75 THEN "Croche pointée"
                WHEN 0.375 THEN "Double croche pointée"
                WHEN 0.1875 THEN "Triple croche pointée"
                WHEN 0.09375 THEN "Quadruple croche pointée"
                // double dotted
                WHEN 14 THEN "Carrée double pointé"
                WHEN 7 THEN "Ronde double pointée"
                WHEN 3.5 THEN "Blanche double pointée"
                WHEN 1.75 THEN "Noire double pointée"
                WHEN 0.875 THEN "Croche double pointé"
                WHEN 0.4375 THEN "Double croche double pointée"
                WHEN 0.21875 THEN "Triple croche double pointée"
                WHEN 0.109375 THEN "Quadruple croche double pointée"
                // triple dotted
                WHEN 7 THEN "Carrée triple pointé"
                WHEN 3.5 THEN "Ronde triple pointée"
                WHEN 1.75 THEN "Blanche triple pointée"
                WHEN 1.875 THEN "Noire triple pointée"
                WHEN 0.4375 THEN "Croche triple pointé"
                WHEN 0.21875 THEN "Double croche triple pointée"
                WHEN 0.109375 THEN "Triple croche triple pointée"
                WHEN 0.0546875 THEN "Quadruple croche triple pointée"
                ELSE "Valeur complexe" END
            AS value
        RETURN value, COUNT(*) AS nb_occurences
        ORDER BY nb_occurences DESC
    """
    with driver.session() as session:
        return session.run(query, source=source, voice_nb=voice_nb).data()

def get_note_duration_stats(driver, source: str, voice_nb: int):
    '''
    Calculates the proportional duration of each note class relative to the total score length.
    Also identifies the percentage of time a note is played as part of a chord.

    In:
        - driver: DB driver connection
        - source: a source to identify one score (the mei file name)
        - voice_nb: the voice in which the calculation is made
    Out:
        a list of dicts including 'note_duration_percentage' and 'chord_time_percentage'
    '''

    query = f"""
        MATCH (e:Event)-->(f:Fact)
        WHERE e.source = $source AND e.type = "note" AND e.voice_nb = $voice_nb
        WITH e, COUNT(f) AS nb_facts WHERE nb_facts > 1
        WITH COLLECT(e.id) AS chord_ids

        MATCH (end:Event {{source: $source, type: "END"}})
        WITH chord_ids, end.start AS total_time ORDER BY end.start DESC LIMIT 1

        MATCH (e2:Event {{voice_nb: $voice_nb}})-->(f:Fact {{source: $source, type: "note"}})
        WITH f.class AS class, f.octave AS octave, coalesce(f.accid_ges, f.accid, 'n') AS accid, 
             f.frequency AS freq, f.duration AS duration, total_time, e2.id AS eid, chord_ids
        ORDER BY class, freq

        RETURN 
            {{class: class, accid: accid, octave: octave}} AS note, 
            SUM(duration) AS total_duration, 
            round(100.0 * SUM(duration) / total_time, 2) AS note_duration_percentage,
            round(100.0 * SUM(CASE WHEN eid IN chord_ids THEN duration ELSE 0 END) / SUM(duration), 1) AS chord_time_percentage
    """
    with driver.session() as session:
        return session.run(query, source=source, voice_nb=voice_nb).data()

def process_melodic_intervals(api_results):
    '''Computes the melodic interval of a list of notes.'''

    INTERVAL_MAP = {
        # Unissons
        (1, 0): ("Unisson juste", "Consonant"), (1, 1): ("Unisson augmenté", "Dissonant"),        
        # Secondes
        (2, 0): ("Seconde diminuée", "Dissonant"), (2, 1): ("Seconde mineure", "Dissonant"),
        (2, 2): ("Seconde majeure", "Dissonant"), (2, 3): ("Seconde augmentée", "Dissonant"), 
        # Tierces
        (3, 2): ("Tierce diminuée", "Dissonant"), (3, 3): ("Tierce mineure", "Consonant"),
        (3, 4): ("Tierce majeure", "Consonant"), (3, 5): ("Tierce augmentée", "Dissonant"),        
        # Quartes
        (4, 4): ("Quarte diminuée", "Dissonant"), (4, 5): ("Quarte juste", "Consonant"),
        (4, 6): ("Quarte augmentée", "Dissonant"), 
        # Quintes
        (5, 6): ("Quinte diminuée", "Dissonant"), (5, 7): ("Quinte juste", "Consonant"),
        (5, 8): ("Quinte augmentée", "Dissonant"),        
        # Sixtes
        (6, 7): ("Sixte diminuée", "Dissonant"), (6, 8): ("Sixte mineure", "Consonant"),
        (6, 9): ("Sixte majeure", "Consonant"), (6, 10): ("Sixte augmentée", "Dissonant"),        
        # Septièmes
        (7, 9): ("Septième diminuée", "Dissonant"), (7, 10): ("Septième mineure", "Dissonant"),
        (7, 11): ("Septième majeure", "Dissonant"),        
        # Octave
        (8, 12): ("Octave juste", "Consonant")
    }

    intervals = []
    previous = None
    name_to_int = {'c': 0, 'd': 1, 'e': 2, 'f': 3, 'g': 4, 'a': 5, 'b': 6}

    for event in api_results:
        if not event['notes'] or event.get('type') == 'rest':
            previous = None
            continue

        current = max(event['notes'], key=lambda x: x['frequency'])

        if previous:
            # Calcul générique
            g1 = name_to_int[previous['class'].lower()] + (previous['octave'] * 7)
            g2 = name_to_int[current['class'].lower()] + (current['octave'] * 7)
            gen_dist = abs(g2 - g1) + 1
            
            # Calcul chromatique
            chroma_dist = abs(current['halfTonesFromA4'] - previous['halfTonesFromA4'])
            
            # Normalisation pour l'octave
            s_gen = ((gen_dist - 1) % 7) + 1
            s_chroma = chroma_dist % 12
            if gen_dist > 1 and (gen_dist - 1) % 7 == 0 and chroma_dist % 12 == 0:
                s_gen, s_chroma = 8, 12

            label, itype = INTERVAL_MAP.get((s_gen, s_chroma), ("Intervalle complexe", "N/A"))
            intervals.append({"interval": label, "type": itype, "from": previous['name'], "to": current['name']})

        previous = current
    return intervals

def get_diatonic_intervals(driver, source: str, voice_nb: int):
    '''Returns the number of each diatonic interval within a specific voice.'''

    query = """
        MATCH (e:Event)-->(f:Fact)
        WHERE e.source = $source AND e.type <> "END" AND e.voice_nb = $voice_nb 
        RETURN e.start AS start, e.type AS type, collect({
            class: f.class, octave: f.octave, name: f.name, 
            frequency: f.frequency, halfTonesFromA4: f.halfTonesFromA4
        }) AS notes
        ORDER BY e.start
    """
    with driver.session() as session:
        data = session.run(query, source=source, voice_nb=voice_nb).data()

    raw_intervals = process_melodic_intervals(data)
    
    stats = {}
    for item in raw_intervals:
        name = f"{item['interval']} ({item['type']})"
        stats[name] = stats.get(name, 0) + 1

    return sorted(
        [{'value': k, 'nb_occurences': v} for k, v in stats.items()],
        key=lambda x: x['nb_occurences'],
        reverse=True
    )
