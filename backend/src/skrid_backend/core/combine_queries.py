#!/usr/bin/env python3
# -*- coding: utf-8 -*-

'''Combines multiple crisp queries into a polyphonic one'''

##-Imports
#---General
import re

#---Project
try:
    from skrid_backend.core.extract_notes_from_query import extract_match_clause, extract_where_clause, extract_return_clause
except ModuleNotFoundError:
    from extract_notes_from_query import extract_match_clause, extract_where_clause, extract_return_clause

##-Functions
def combine_polyphonic_queries(queries):
    """
    Combines multiple crisp queries into a polyphonic query where each pattern appears in a different voice,
    and all patterns are simultaneous.

    Parameters:
        queries (list of str): List of crisp Cypher queries to be combined.

    Returns:
        str: A combined polyphonic Cypher query.
    """
    combined_query_parts = []
    with_clauses = []
    return_clauses = []
    propagating_with_clause_values = []

    for idx, query in enumerate(queries):
        # Extract parts of the query
        match_clause = extract_match_clause(query)
        where_clause = extract_where_clause(query)
        return_clause = extract_return_clause(query)

        # Find the first event in the event chain
        first_event_match = re.search(r'\((e\d+):Event\)', match_clause)
        if not first_event_match:
            raise ValueError(f"No event node found in the query at index {idx}.")
        first_event = first_event_match.group(1)

        # Modify the MATCH clause to include measure
        if idx == 0:
            # For the first query, we expect the measure to be in the MATCH clause already, defined as m
            pass
        else:
            # For subsequent queries, we expect the measure to be in the MATCH clause already, also defined as m
            # We remove the :Measure node typing
            match_clause = re.sub(r'\(m:Measure\)', r'(m)', match_clause)
            where_clause += '\nAND ' + ' AND '.join([f'e0.voice_nb <> voice_nb_{i+1}' for i in range(idx)]) + f'\nAND {first_event}.start = start'

        # Append modified query parts
        combined_query_parts.append(f'{match_clause}\n{where_clause}')

        # Extract variables from the return clause
        return_vars = re.findall(r'\b([\w\.]+) AS (\w+)', return_clause)
        return_var_clauses = [f"{original} AS {alias}_{idx+1}" for original, alias in return_vars]

        # Build WITH clause for passing variables
        if idx == 0:
            with_clause = f'WITH {", ".join(return_var_clauses)}, {first_event}.voice_nb AS voice_nb_{idx+1}, m, {first_event}.start AS start'
            
        else:
            with_clause = f'WITH {", ".join(propagating_with_clause_values + return_var_clauses)}, {first_event}.voice_nb AS voice_nb_{idx+1}, m, start'
        
        # Update values that will be propagated
        propagating_with_clause_values.extend([f'{alias}_{idx+1}' for original, alias in return_vars] + [f'voice_nb_{idx+1}'])

        with_clauses.append(with_clause)

        # Adjust return clauses to include suffixed variable names
        return_clauses.extend([f'{alias}_{idx+1}' for _, alias in return_vars])

    # Combine all query parts
    combined_query = ''
    for i in range(len(queries)):
        combined_query += f'{combined_query_parts[i]}\n{with_clauses[i]}\n'

    combined_return_clause = 'RETURN ' + ', '.join(return_clauses)

    # Final assembly
    combined_query += f'{combined_return_clause}'

    return combined_query

##-Run
if __name__ == "__main__":
    q1 = """MATCH
(tp:TopRhythmic)-[:RHYTHMIC]->(m:Measure),
 (m)-[:HAS]->(e0:Event),
 (e0:Event)-[n0:NEXT]->(e1:Event)-[n1:NEXT]->(e2:Event)-[n2:NEXT]->(e3:Event)-[n3:NEXT]->(e4:Event),
 (e0)--(f0:Fact),
 (e1)--(f1:Fact),
 (e2)--(f2:Fact),
 (e3)--(f3:Fact),
 (e4)--(f4:Fact)
WHERE
toInteger(f0.frequency) = toInteger(440) AND
toInteger(f1.frequency) = toInteger(466.16376) AND
toInteger(f2.frequency) = toInteger(440) AND
toInteger(f3.frequency) = toInteger(391.99544) AND
toInteger(f4.frequency) = toInteger(587.32954) AND
e0.duration = 0.25 AND
e1.duration = 0.25 AND
e2.duration = 0.25 AND
e3.duration = 0.25 AND
e4.duration = 0.25
RETURN
e0.duration AS duration_0, e0.dots AS dots_0, e0.start AS start_0, e0.end AS end_0, e0.id AS id_0, 
e1.duration AS duration_1, e1.dots AS dots_1, e1.start AS start_1, e1.end AS end_1, e1.id AS id_1, 
e2.duration AS duration_2, e2.dots AS dots_2, e2.start AS start_2, e2.end AS end_2, e2.id AS id_2, 
e3.duration AS duration_3, e3.dots AS dots_3, e3.start AS start_3, e3.end AS end_3, e3.id AS id_3, 
e4.duration AS duration_4, e4.dots AS dots_4, e4.start AS start_4, e4.end AS end_4, e4.id AS id_4, 
f0.octave AS octave_0, f0.class AS pitch_0, f0.accid AS accid_0, f0.accid_ges AS accid_ges_0, 
f1.octave AS octave_1, f1.class AS pitch_1, f1.accid AS accid_1, f1.accid_ges AS accid_ges_1, 
f2.octave AS octave_2, f2.class AS pitch_2, f2.accid AS accid_2, f2.accid_ges AS accid_ges_2, 
f3.octave AS octave_3, f3.class AS pitch_3, f3.accid AS accid_3, f3.accid_ges AS accid_ges_3, 
f4.octave AS octave_4, f4.class AS pitch_4, f4.accid AS accid_4, f4.accid_ges AS accid_ges_4, 
e0.source AS source, e0.start AS start, e4.end AS end"""

    q2 = """MATCH
(tp:TopRhythmic)-[:RHYTHMIC]->(m:Measure),
 (m)-[:HAS]->(e0:Event),
 (e0:Event)-[n0:NEXT]->(e1:Event)-[n1:NEXT]->(e2:Event)-[n2:NEXT]->(e3:Event),
 (e0)--(f0:Fact),
 (e1)--(f1:Fact),
 (e2)--(f2:Fact),
 (e3)--(f3:Fact)
WHERE
toInteger(f0.frequency) = toInteger(293.66477) AND
toInteger(f1.frequency) = toInteger(293.66477) AND
toInteger(f2.frequency) = toInteger(261.62557) AND
toInteger(f3.frequency) = toInteger(293.66477) AND
e0.duration = 0.25 AND
e1.duration = 0.25 AND
e2.duration = 0.25 AND
e3.duration = 0.25
RETURN
e0.duration AS duration_0, e0.dots AS dots_0, e0.start AS start_0, e0.end AS end_0, e0.id AS id_0, 
e1.duration AS duration_1, e1.dots AS dots_1, e1.start AS start_1, e1.end AS end_1, e1.id AS id_1, 
e2.duration AS duration_2, e2.dots AS dots_2, e2.start AS start_2, e2.end AS end_2, e2.id AS id_2, 
e3.duration AS duration_3, e3.dots AS dots_3, e3.start AS start_3, e3.end AS end_3, e3.id AS id_3, 
f0.octave AS octave_0, f0.class AS pitch_0, f0.accid AS accid_0, f0.accid_ges AS accid_ges_0, 
f1.octave AS octave_1, f1.class AS pitch_1, f1.accid AS accid_1, f1.accid_ges AS accid_ges_1, 
f2.octave AS octave_2, f2.class AS pitch_2, f2.accid AS accid_2, f2.accid_ges AS accid_ges_2, 
f3.octave AS octave_3, f3.class AS pitch_3, f3.accid AS accid_3, f3.accid_ges AS accid_ges_3, 
e0.source AS source, e0.start AS start, e3.end AS end"""

    q = combine_polyphonic_queries([q1, q2])
    print(q)
