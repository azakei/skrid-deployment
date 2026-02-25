#!/usr/bin/env pythonvoice_nb
# -*- coding: utf-8 -*-

'''Defines an API to interface the features'''

##-Imports
#---General
from flask import Flask, request, jsonify, render_template
from ast import literal_eval
import os
from random import randint

from neo4j import Record

#---Project
from skrid_backend.core.reformulation_V3 import reformulate_fuzzy_query
from skrid_backend.db.neo4j_connection import connect_to_neo4j, run_query
from skrid_backend.core.process_results import (
    process_results_to_text,
    process_results_to_json,
    process_crisp_results_to_json,
)
from skrid_backend.core.process_polyphonic_results import process_polyphonic_results_to_json
from skrid_backend.core.combine_queries import combine_polyphonic_queries
from skrid_backend.utils import (
    check_notes_input_format,
    create_query_from_list_of_notes,
    create_query_from_contour,
    check_contour_input_format
)

from skrid_backend.core.stats import (
    has_anacrusis,
    get_nb_measures,
    get_scale,
    get_nb_voices,
    get_ambitus,
    get_last_note,
    get_nb_rests,
    get_exact_pitch_occurences,
    get_first_note_of_measure_occurences,
    get_rythmic_value_occurences,
    get_note_duration_stats,
    get_diatonic_intervals
)

from skrid_backend.core.compute_modes import get_mode_based_on_tonic

##-Init
uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
user = os.getenv("NEO4J_USER", "neo4j")
password = os.getenv("NEO4J_PASSWORD", "12345678")

DEBUG = True
HOST = '0.0.0.0'
PORT = 5000

recording_to_notes_not_imported = True


def import_recording_to_notes():
    """Lazily import ``RecordingToNotes`` to avoid slowing API cold starts."""

    global recording_to_notes_not_imported
    global RecordingToNotes

    if recording_to_notes_not_imported:
        from skrid_backend.audio.recording_to_notes import RecordingToNotes

        recording_to_notes_not_imported = False


app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024**2 # 16 MB
app.config['UPLOAD_FOLDER'] = 'uploads/'


##-Functions
def does_query_edits_db(query: str):
    '''
    Checks if the query contains some keywords that modify the database.

    Args:
        query: the cypher query
    
    Returns:
        True if `query` would modify the database, False otherwise
    '''

    keywords = ('create', 'delete', 'set', 'remove', 'detach', 'load')
    for k in keywords:
        if k in query.lower():
            print(f'Query contains "{k.upper()}" keyword. Aborting it.')
            return True

    return False

def send_query(query: str) -> list[Record]:
    '''
    Sends a crisp query to the database.
    It first checks that the query does not edit the database.

    In:
        - query: the crisp query to send to the database
    Out:
        The results from the database.
    '''

    if does_query_edits_db(query):
        raise PermissionError('Operation not allowed: the query edits the database.')

    driver = connect_to_neo4j(uri, user, password)

    results = run_query(driver, query)
    driver.close()

    return results

def get_collections_names() -> list[str]:
    '''Returns the list of the available collections in the database'''

    query = 'MATCH (s:Score) RETURN DISTINCT s.collection AS collection_name'
    results = send_query(query)
    collections = [k.get('collection_name') for k in results]

    return collections


##-Routes
#---Get
@app.route('/ping', methods=['GET'])
def ping():
    return jsonify({'message': 'pong'})

@app.route('/collections-names', methods=['GET'])
def collections_names():
    '''
    This endpoints returns the list of collections names.

    Returns:
        The collections names, in a list of strings
        E.g `["Albert Poulain", "Francois-Marie Luzel", "Joseph Mahe Original"]`
    '''

    try:
        collections = get_collections_names()

        return jsonify(collections)

    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/collection/<collection_name>', methods=['GET'])
def collection(collection_name: str):
    '''
    This endpoint returns the sources (MEI file names) of the scores contained in the specified collection.

    URL data:
        - collection_name: the name of the collection.

    If `collection_name` is not in the database, an error with code 400 is returned.

    Returns:
        The MEI file names from the collection `collection_name`, in a list of string.
        E.g `["luzel1.mei", "luzel2.mei", ...]`
    '''

    try:
        collections = get_collections_names()

        if collection_name not in collections:
            raise ValueError(f'The collection "{collection_name}" was not found in the database')

        query = f'MATCH (s:Score) WHERE s.collection CONTAINS "{collection_name}" RETURN s.source as source ORDER BY s.source'
        results = send_query(query)
        sources = [k.get('source') for k in results]

        return jsonify(sources)

    except Exception as e:
        return jsonify({'error': str(e)}), 400


#---Post
@app.route('/generate-query', methods=['POST']) #TODO: not used by frontend
def generate_query():
    '''
    This endpoint makes a fuzzy query from notes, filters and fuzzy parameters.

    Data to post:
    ```
    {
        'notes': str,
        'pitch_distance': float,
        'duration_factor': float,
        'duration_gap': float,
        'alpha': float,
        'allow_transposition': bool,
        'allow_homothety': bool,
        'incipit_only': bool,
        'collection': str
    }
    ```

    Format of `notes`:
        - For a normal search: see the documentation of `check_notes_input_format`. In the shape of ` "[([note1, ...], duration, dots), ...]"`, e.g `[(["c#/5", "d/5"], 4, 0), (['c/5'], 16, 0)]`.
        - For a contour search: check the documentation of `check_contour_input_format` (not written yet ...)

    If some parameters (apart `notes`) are not specified, they will take their default values.

    Returns:
        `{ 'query': q }`, where `q` (str) is the fuzzy query generated from the input.
    '''

    data = request.get_json()

    try:
        contour_search = data.get('contour_match', False)

        if contour_search:
            contour = data['notes']
            contour = check_contour_input_format(contour)
            query = create_query_from_contour(
                contour,
                data.get('incipit_only', False),
                data.get('collection')
            )
        else:
            notes = data['notes']

            #---Convert string to list
            notes_chords = check_notes_input_format(notes)

            query = create_query_from_list_of_notes(
                notes_chords,
                float(data.get('pitch_distance', 0.0)),
                float(data.get('duration_factor', 1.0)),
                float(data.get('duration_gap', 0.0)),
                float(data.get('alpha', 0.0)),
                data.get('allow_transposition', False),
                data.get('allow_homothety', False),
                data.get('incipit_only', False),
                data.get('collection', None)
            )

        return jsonify({'query': query})

    except Exception as e:
        print(e)
        return jsonify({'error': str(e)}), 400

@app.route('/execute-fuzzy-query', methods=['POST']) #TODO: not used by frontend
def execute_query():
    '''
    This endpoint sends a fuzzy query, and return the processed results

    If the query contains a keyword editing the database, then it is aborted.

    Data to post:
    ```
    { 'query': str }
    ```

    Returns the results, in the following format: `{ 'results': r }`, where `r` has the following shape:
        ```
        [
            {
                'source': str,
                'number_of_occurrences': int,
                'max_match_degree': int,       (opt)
                'matches': [                   (opt)
                    {
                        'overall_degree': int,
                        'notes': [
                            {
                                'note_deg': int,
                                'pitch_deg': int,
                                'duration_deg': int,
                                'sequencing_deg': int,
                                'id': str
                            },
                            ...
                        ]
                    },
                    ...
                ]
            },
            ...
        ]
        ```
    '''

    data = request.get_json()
    try:
        fuzzyQuery = data['query']
        crispQuery = reformulate_fuzzy_query(fuzzyQuery)

        result = send_query(crispQuery)
        output = process_results_to_json(result, fuzzyQuery)

        return jsonify({'results': output})

    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/execute-crisp-query', methods=['POST']) #TODO: not used by frontend
def execute_crisp_query():
    '''
    This endpoint sends a crisp query to the database.

    If the query contains a keyword editing the database, then it is aborted.

    Data to post:
    ```
    { 'query': str }
    ```

    Returns `{ 'results': r }`, where `r` is a list of json.
    '''

    data = request.get_json()
    try:
        query = data.get('query')

        result = send_query(query)
        results_as_dicts = [record.data() for record in result] # Convert Neo4j Record objects to dictionaries

        return jsonify({'results': results_as_dicts})

    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/search-results', methods=['POST'])
def search_results():
    '''
    This endpoint receives the melody and search parameters and returns the associated (processed) results.

    Internally, a fuzzy query is created from the melody and parameters.
    Then it is converted to a crisp query, that is send to the database.
    Finally, the results are processed (sorted by match degree, grouped by source) to json.

    Data to post:
        ```
        {
            'notes': str,
            'pitch_distance': float,
            'duration_factor': float,
            'duration_gap': float,
            'alpha': float,
            'allow_transposition': bool,
            'allow_homothety': bool,
            'incipit_only': bool,
            'collection': str,
            'mode': str
        }
        ```

        For polyphonic queries, supply a list for `notes` where each entry corresponds to a
        monophonic voice, and provide parameter lists of the same length for
        `pitch_distance`, `duration_factor`, `duration_gap`, `allow_transposition`,
        `allow_homothety`, and `mode`. The `alpha`, `incipit_only`, and `collection`
        parameters remain single values and are shared across voices.

        Format of `notes`:
            - For a normal search: see the documentation of `check_notes_input_format`. In the shape of ` "[([note1, ...], duration, dots), ...]"`, e.g `[(['c#/5', 'd/5'], 4, 0), (['c/5'], 16, 0)]`.
            - For a contour search: check the documentation of `check_contour_input_format` (not written yet ...)

        If some parameters (apart `notes`) are not specified, they will take their default values.

    Returns:
        The results, in the following format: `{ 'results': r }`, where `r` has the following shape:
        ```
        [
            {
                'source': str,
                'number_of_occurrences': int,
                'max_match_degree': int,       (opt)
                'matches': [                   (opt)
                    {
                        'overall_degree': int,
                        'notes': [
                            {
                                'note_deg': int,
                                'pitch_deg': int,
                                'duration_deg': int,
                                'sequencing_deg': int,
                                'id': str
                            },
                            ...
                        ]
                    },
                    ...
                ]
            },
            ...
        ]
        ```
    '''

    data = request.get_json()

    try:
        contour_search = data.get('contour_match', False)

        if contour_search:
            contour = data['notes']
            contour = check_contour_input_format(contour)
            fuzzy_query = create_query_from_contour(
                contour,
                data.get('incipit_only', False),
                data.get('collection'),
            )

            crisp_query = reformulate_fuzzy_query(fuzzy_query)
            result = send_query(crisp_query)
            output = process_results_to_json(result, fuzzy_query)

            return jsonify({'results': output})

        notes = data['notes']

        # Polyphonic inputs are represented as parallel lists of parameters.
        polyphonic_markers = (
            data.get('pitch_distance'),
            data.get('duration_factor'),
            data.get('duration_gap'),
            data.get('allow_transposition'),
            data.get('allow_homothety'),
            data.get('mode'),
        )
        is_polyphonic = isinstance(notes, list) and any(
            isinstance(marker, list) for marker in polyphonic_markers
        )

        if not is_polyphonic:
            #---Convert string to list
            if not isinstance(notes, str):
                notes = str(notes)
            notes_chords = check_notes_input_format(notes)

            fuzzy_query = create_query_from_list_of_notes(
                notes_chords,
                float(data.get('pitch_distance', 0.0)),
                float(data.get('duration_factor', 1.0)),
                float(data.get('duration_gap', 0.0)),
                float(data.get('alpha', 0.0)),
                data.get('allow_transposition', False),
                data.get('allow_homothety', False),
                data.get('incipit_only', False),
                data.get('collection'),
                data.get('mode', '')
            )
            crisp_query = reformulate_fuzzy_query(fuzzy_query)
            result = send_query(crisp_query)
            output = process_results_to_json(result, fuzzy_query)

            return jsonify({'results': output})

        # Polyphonic search -------------------------------------------------
        if not notes:
            raise ValueError('Polyphonic search requires at least one set of notes')

        def _normalize_parameter(values, expected_length, default_value=None):
            if isinstance(values, list):
                normalized = values
            elif values is None:
                normalized = []
            else:
                normalized = [values]

            if not normalized:
                normalized = [default_value for _ in range(expected_length)]

            if len(normalized) != expected_length:
                raise ValueError(
                    f'Parameter lengths mismatch: expected {expected_length} values, '
                    f'but got {len(normalized)}'
                )

            return normalized

        def _to_bool(value):
            if isinstance(value, bool):
                return value
            if isinstance(value, str):
                return value.strip().lower() in {'1', 'true', 'yes', 'on'}
            return bool(value)

        num_voices = len(notes)

        pitch_distances = [
            float(v) if v is not None else 0.0
            for v in _normalize_parameter(data.get('pitch_distance'), num_voices, 0.0)
        ]
        duration_factors = [
            float(v) if v is not None else 1.0
            for v in _normalize_parameter(data.get('duration_factor'), num_voices, 1.0)
        ]
        duration_gaps = [
            float(v) if v is not None else 0.0
            for v in _normalize_parameter(data.get('duration_gap'), num_voices, 0.0)
        ]
        allow_transpositions = [
            _to_bool(v) if v is not None else False
            for v in _normalize_parameter(data.get('allow_transposition'), num_voices, False)
        ]
        allow_homotheties = [
            _to_bool(v) if v is not None else False
            for v in _normalize_parameter(data.get('allow_homothety'), num_voices, False)
        ]
        modes = [
            str(v) if v is not None else None
            for v in _normalize_parameter(data.get('mode'), num_voices, None)
        ]
        # quick fix for '' mode
        modes = [m if m != '' else None for m in modes]

        alpha = float(data.get('alpha', 0.0))
        incipit_only = data.get('incipit_only', False)
        collection = data.get('collection')

        fuzzy_queries: list[str] = []
        crisp_queries: list[str] = []

        for idx, voice_notes in enumerate(notes):
            if not isinstance(voice_notes, str):
                voice_notes = str(voice_notes)
            notes_chords = check_notes_input_format(voice_notes)
            fuzzy_query = create_query_from_list_of_notes(
                notes_chords,
                pitch_distances[idx],
                duration_factors[idx],
                duration_gaps[idx],
                alpha,
                allow_transpositions[idx],
                allow_homotheties[idx],
                incipit_only,
                collection,
                modes[idx],
            )
            fuzzy_queries.append(fuzzy_query)

            crisp_query = reformulate_fuzzy_query(fuzzy_query)
            crisp_queries.append(crisp_query)

        combined_crisp_query = combine_polyphonic_queries(crisp_queries)
        result = send_query(combined_crisp_query)
        output = process_polyphonic_results_to_json(result, fuzzy_queries)

        return jsonify({'results': output})

    except Exception as e:
        print(e)
        return jsonify({'error': str(e)}), 400

@app.route('/convert-recording', methods=['POST'])
def convert_recording_to_notes():
    '''
    This endpoint converts an audio file to an array of notes (using spotify's `basic-pitch`).

    Data to post: the audio file.

    Returns `{ 'notes': n }` or `{ 'error': str }`, where `n` is in the following format:
    ```
    [
        [[note1_str, ...], duration_str, dots],
        ...
    ]
    ```
    '''

    try:
        #---Get the file and save it
        uploaded_file = request.files['file']

        if uploaded_file.filename == None:
            return jsonify({'error': 'no file given'}), 400

        # Make a file name with a random nonce
        fn_nonce = randint(100000, 9999999)
        get_ext = lambda x: x[len(x) - x.find('.'):] # function that retrieve the file extension from a string
        ext = get_ext(uploaded_file.filename)
        fn = app.config['UPLOAD_FOLDER'] + f'audio_{fn_nonce}.{ext}'
        uploaded_file.save(fn)

        #---Convert it
        import_recording_to_notes()
        C = RecordingToNotes()
        notes = C.get_notes(fn)

        #---Delete the file
        os.remove(fn)

        notes_json = [c.to_array_format(duration_format='str') for c in notes]

        return jsonify({'notes': notes_json})

    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/score-stats', methods=['POST'])
def stats():
    '''
    This endpoint retrives the source of a score and a voice number and returns the corresponding statistics.


    Retrived data:
    ```
    {
        'source': str,
        'voice_nb': int
    }
    ```
    
    Data to get:
    ```
    {
        'has_anacrusis': json,
        'get_scale': json,
        'get_nb_voices': json,
        'get_ambitus': json,
        'get_last_note': json,
        'get_nb_rests': json
        'get_exact_pitch_occurences': json,
        'get_first_note_of_measure_occurences': json,
        'get_rythmic_value_occurences': R_get_rythmjsonic_value_occurences,
        'get_note_duration_stats': json,
        'get_diatonic_intervals': json
    }
    ```
    '''

    data = request.get_json()
    source = data.get('source')
    voice_nb = data.get('voice_nb', 1)
    
    if not source:
        return jsonify({'error': 'Source is missing'}), 400

    try:

        #---Initializes the driver
        driver = connect_to_neo4j(uri, user, password)

        #---Calls stats.py functions
        R_has_anacrusis = has_anacrusis(driver, source)
        R_get_nb_measures = get_nb_measures(driver, source)
        R_get_scale = get_scale(driver, source)
        R_get_nb_voices = get_nb_voices(driver, source)
        R_get_ambitus = get_ambitus(driver, source, voice_nb)
        R_get_last_note = get_last_note(driver, source, voice_nb)
        R_get_nb_rests = get_nb_rests(driver, source, voice_nb)
        R_get_exact_pitch_occurences = get_exact_pitch_occurences(driver, source, voice_nb)
        R_get_first_note_of_measure_occurences = get_first_note_of_measure_occurences(driver, source, voice_nb)
        R_get_rythmic_value_occurences = get_rythmic_value_occurences(driver, source, voice_nb)
        R_get_note_duration_stats = get_note_duration_stats(driver, source, voice_nb)
        R_get_diatonic_intervals = get_diatonic_intervals(driver, source, voice_nb)

        #---Closes the driver
        driver.close()

        #---Returns the results for each stat
        return (jsonify({'has_anacrusis': R_has_anacrusis,
        'get_nb_measures': R_get_nb_measures,
        'get_scale': R_get_scale,
        'get_nb_voices': R_get_nb_voices,
        'get_ambitus': R_get_ambitus,
        'get_last_note': R_get_last_note,
        'get_nb_rests': R_get_nb_rests,
        'get_exact_pitch_occurences': R_get_exact_pitch_occurences,
        'get_first_note_of_measure_occurences': R_get_first_note_of_measure_occurences,
        'get_rythmic_value_occurences': R_get_rythmic_value_occurences,
        'get_note_duration_stats': R_get_note_duration_stats,
        'get_diatonic_intervals': R_get_diatonic_intervals}))
    
    except Exception as e:
        return jsonify({
            'error': str(e),
            'location': traceback.format_list(traceback.extract_tb(e.__traceback__))[-1]
        }), 400

##-Run
if __name__ == '__main__':
    from sys import argv

    if len(argv) <= 1:
        print('--------------------------------------')
        print('To launch without the debug mode, run:')
        print(f'    {argv[0]} nodebug')
        print('--------------------------------------')

    else:
        if argv[1].lower() == 'nodebug':
            DEBUG = False

    app.run(debug=DEBUG, host=HOST, port=PORT)
