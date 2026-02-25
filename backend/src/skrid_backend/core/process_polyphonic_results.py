import json
import re
from typing import Any

from skrid_backend.core.process_results import (
    DEFAULT_AGGREGATION_OPERATOR,
    aggregate_degrees,
    get_ordered_results,
)


def get_polyphonic_ordered_results(
    polyphonic_result, fuzzy_queries, voice_aggregate=DEFAULT_AGGREGATION_OPERATOR
):
    """
    Produce an ordered, per-polyphonic-sequence structure using get_ordered_results for each voice.

    Inputs:
      - polyphonic_result: list of rows from the combined (polyphonic) crisp query
      - fuzzy_queries: list of fuzzy monophonic queries (same order as the voices: voice 1 → fuzzy_queries[0], etc.)
      - voice_aggregate: aggregation function to combine per-voice degrees into a polyphonic degree

    Returns:
      A list of tuples:
        [
          (
            poly_source,            # if all voices share same source; else None
            per_voice_starts,       # list of start values, one per voice
            per_voice_ends,         # list of end values, one per voice
            poly_sequence_degree,   # aggregated degree across voices for this synchronized instance
            per_voice_details       # list (len = nb_voices) of the per-voice tuple returned by get_ordered_results with voice index appended to each note detail
            voice_degrees          # list of per-voice sequence degrees
          ),
          ...,
        ]
    """

    VOICE_SUFFIX_RE = re.compile(r"^(?P<base>.+?)_(?P<voice>\d+)$")

    def _detect_voices_from_row(row):
        """Return sorted unique voice indices detected from keys that end with _<voice>."""
        voices = set()
        for k in row.keys():
            m = VOICE_SUFFIX_RE.match(k)
            if m:
                voices.add(int(m.group("voice")))
        return sorted(voices)

    def _extract_voice_positions(row):
        """Return the ordered list of voice positions for the current row.

        Each combined crisp query exposes columns named ``voice_nb_<i>`` indicating the
        identifier of the voice that matched the ``i``-th fuzzy query.  These indices
        are stable across rows even if the identifiers they point to are not, so we rely
        on them to keep the mapping between query order and row content.
        """

        voice_positions = []
        idx = 1
        while f"voice_nb_{idx}" in row:
            voice_positions.append(idx)
            idx += 1

        if voice_positions:
            return voice_positions

        # Fall back to suffix detection (e.g. if voice_nb_* columns are missing).
        return _detect_voices_from_row(row)

    def _strip_voice_suffix(k, voice):
        """If key ends with _<voice>, strip that suffix; otherwise return None to ignore the key for this voice."""
        m = VOICE_SUFFIX_RE.match(k)
        if not m:
            return None
        if int(m.group("voice")) != voice:
            return None
        return m.group("base")

    def _make_monophonic_row_from_poly_row(poly_row, voice):
        """
        Build a monophonic-like row dict for one voice by:
        - keeping only keys that end with _<voice>
        - stripping the _<voice> suffix
        """
        mono = {}
        for k, v in poly_row.items():
            base = _strip_voice_suffix(k, voice)
            if base is not None:
                mono[base] = v
        return mono

    if not polyphonic_result:
        return []

    # 1) Detect how many voices from the first row
    voice_positions = _extract_voice_positions(polyphonic_result[0])
    if not voice_positions:
        # No voice suffixes detected → treat as monophonic fallback
        # (Shouldn't happen in polyphonic context, but we guard anyway.)
        voice_positions = [1]
    nb_voices = len(voice_positions)

    if len(fuzzy_queries) != nb_voices:
        raise ValueError(f"Expected {nb_voices} fuzzy queries (one per voice), got {len(fuzzy_queries)}.")

    # --- Merge following the DB row order in polyphonic_result
    merged = []
    for poly_row in polyphonic_result:
        row_voice_positions = _extract_voice_positions(poly_row)
        if len(row_voice_positions) != nb_voices:
            raise ValueError(
                "Inconsistent number of voices detected across polyphonic results: "
                f"expected {nb_voices}, found {len(row_voice_positions)} in row {poly_row}."
            )

        per_voice_starts = []
        per_voice_ends = []
        per_voice_details = []
        voice_degrees = []
        sources = set()

        for query_idx, voice_position in enumerate(row_voice_positions):
            mono_row = _make_monophonic_row_from_poly_row(poly_row, voice_position)

            voice_results = get_ordered_results([mono_row], fuzzy_queries[query_idx])
            if not voice_results:
                # If the sequence is filtered out (e.g. degree below alpha), skip the row entirely.
                voice_degrees = []
                break

            target_source = mono_row.get("source")
            target_start = mono_row.get("start")
            target_end = mono_row.get("end")

            entry = next(
                (
                    res
                    for res in voice_results
                    if res[0] == target_source and res[1] == target_start and res[2] == target_end
                ),
                voice_results[0],
            )

            source_v, start_v, end_v, seq_deg_v, note_details_v = entry

            per_voice_starts.append(start_v)
            per_voice_ends.append(end_v)
            sources.add(source_v)

            actual_voice_id = mono_row.get("voice_nb", voice_position)
            notes_with_voice = [note + (actual_voice_id,) for note in note_details_v]
            per_voice_details.append(notes_with_voice)
            voice_degrees.append(seq_deg_v)

        if not voice_degrees:
            # All voices must contribute; skip inconsistent rows.
            continue

        poly_source = sources.pop() if len(sources) == 1 else None
        poly_sequence_degree = aggregate_degrees(voice_aggregate, voice_degrees)

        merged.append(
            (
                poly_source,
                per_voice_starts,
                per_voice_ends,
                poly_sequence_degree,
                per_voice_details,
                voice_degrees,
            )
        )

    # Optional: sort by aggregated degree (desc), then start
    merged.sort(key=lambda t: (t[3] if t[3] is not None else -1, t[1]), reverse=True)
    return merged


def process_polyphonic_results_to_text(
    polyphonic_result, fuzzy_queries, voice_aggregate=DEFAULT_AGGREGATION_OPERATOR
):
    """
    Human-readable textual version of polyphonic results.

    For each polyphonic (synchronized) match:
      - Shows the source, overall aggregated degree, and per-voice segments.
      - Within each voice: lists notes with all fuzzy degree details.

    Parameters
    ----------
    polyphonic_result : list
        Result of the combined polyphonic crisp query (from run_query)
    fuzzy_queries : list
        Fuzzy queries corresponding to each voice (same order as voices)
    voice_aggregate : callable
        Aggregation function used to compute overall polyphonic degree
    """
    sequence_details = get_polyphonic_ordered_results(
        polyphonic_result,
        fuzzy_queries,
        voice_aggregate=voice_aggregate,
    )
    if not sequence_details:
        return "No polyphonic results found.\n"

    res = ""
    for idx, (source, per_voice_starts, per_voice_ends, overall_degree, per_voice_details, voice_degrees) in enumerate(
        sequence_details, start=1
    ):
        res += f"=== Polyphonic Match {idx} ===\n"
        res += f"Source: {source}\n"
        res += f"Overall Polyphonic Degree: {overall_degree}\n"
        res += f"Number of Voices: {len(per_voice_starts)}\n\n"

        # Go voice by voice
        for voice_idx, note_details_with_voice in enumerate(per_voice_details, start=1):
            start_v = per_voice_starts[voice_idx - 1]
            end_v = per_voice_ends[voice_idx - 1]

            res += f"  Voice {voice_idx}:\n"
            res += f"    Voice Degree: {voice_degrees[voice_idx - 1]}\n"
            res += f"    Start: {start_v}, End: {end_v}\n"

            # Notes
            for n_idx, (
                note,
                pitch_deg,
                duration_deg,
                sequencing_deg,
                note_deg,
                membership_functions_degrees,
                _voice_id,
            ) in enumerate(note_details_with_voice, start=1):
                res += f"      Note {n_idx}: {note}\n"
                res += f"        Pitch Degree: {pitch_deg}\n"
                res += f"        Duration Degree: {duration_deg}\n"
                res += f"        Sequencing Degree: {sequencing_deg}\n"

                if membership_functions_degrees:
                    membership_functions_degrees_str = membership_functions_degrees
                    res += f"        Fuzzy Functions Degrees: {membership_functions_degrees_str}\n"

                res += f"        Aggregated Note Degree: {note_deg}\n"

            res += "\n"

        res += "-----------------------------\n\n"

    return res


def process_polyphonic_results_to_dict(
    polyphonic_result, fuzzy_queries, voice_aggregate=DEFAULT_AGGREGATION_OPERATOR
):
    """
    Process the synchronized polyphonic results into a structured dictionary format.

    The resulting structure mirrors the monophonic `process_results_to_dict`, but it
    introduces a polyphonic layer where each source contains multiple voices, and each
    voice contains its ordered notes.
    """

    sequence_details = get_polyphonic_ordered_results(
        polyphonic_result,
        fuzzy_queries,
        voice_aggregate=voice_aggregate,
    )

    res = []
    for source, per_voice_starts, per_voice_ends, overall_degree, per_voice_details, voice_degrees in sequence_details:
        poly_dict: dict[str, Any] = {
            "source": source,
            "overall_degree": overall_degree,
            "voices": [],
        }

        for voice_idx, note_details_with_voice in enumerate(per_voice_details, start=1):
            voice_entry: dict[str, Any] = {
                "voice_index": voice_idx,
                "start": per_voice_starts[voice_idx - 1],
                "end": per_voice_ends[voice_idx - 1],
                "voice_degree": voice_degrees[voice_idx - 1],
                "notes": [],
            }

            for note, pitch_deg, duration_deg, sequencing_deg, note_deg, membership_functions_degrees, voice_id in note_details_with_voice:
                note_dict: dict[str, Any] = {
                    "note": note.to_dict(),
                    "pitch_deg": pitch_deg,
                    "duration_deg": duration_deg,
                    "sequencing_deg": sequencing_deg,
                    "note_deg": note_deg,
                    "voice": voice_id if voice_id is not None else voice_idx,
                }

                if membership_functions_degrees:
                    note_dict["membership_functions_degrees"] = membership_functions_degrees

                voice_entry["notes"].append(note_dict)

            poly_dict["voices"].append(voice_entry)

        res.append(poly_dict)

    return res


def unify_polyphonic_results(query_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Group polyphonic matches by source, mirroring `unify_results` for monophonic queries.

    The returned structure aggregates occurrences per source, tracks the maximum overall
    degree across matches, and preserves per-voice details for each match.
    """

    def make_match(match: dict[str, Any]) -> dict[str, Any]:
        voices: list[dict[str, Any]] = []
        for voice in match.get("voices", []):
            voice_entry: dict[str, Any] = {
                "voice_index": voice.get("voice_index"),
                "start": voice.get("start"),
                "end": voice.get("end"),
                "voice_degree": voice.get("voice_degree"),
                "notes": [],
            }

            for note in voice.get("notes", []):
                note_entry: dict[str, Any] = {
                    "voice": note.get("voice", voice.get("voice_index")),
                    "note_deg": note.get("note_deg"),
                    "pitch_deg": note.get("pitch_deg"),
                    "duration_deg": note.get("duration_deg"),
                    "sequencing_deg": note.get("sequencing_deg"),
                }

                note_id = note.get("note", {}).get("id") if isinstance(note.get("note"), dict) else None
                if note_id is not None:
                    note_entry["id"] = note_id

                if "membership_functions_degrees" in note:
                    note_entry["membership_functions_degrees"] = note["membership_functions_degrees"]

                voice_entry["notes"].append(note_entry)

            voices.append(voice_entry)

        return {
            "overall_degree": match.get("overall_degree"),
            "voices": voices,
        }

    results_dict: dict[str | None, dict[str, Any]] = {}
    seen_sources: list[str | None] = []

    for match in query_results:
        src = match.get("source")

        if src not in seen_sources:
            seen_sources.append(src)
            res_entry: dict[str, Any] = {
                "source": src,
                "number_of_occurrences": 1,
                "max_match_degree": match.get("overall_degree"),
                "matches": [make_match(match)],
            }
            results_dict[src] = res_entry
        else:
            existing = results_dict[src]
            existing["number_of_occurrences"] += 1
            if match.get("overall_degree") is not None and (
                existing.get("max_match_degree") is None
                or match.get("overall_degree") > existing.get("max_match_degree")
            ):
                existing["max_match_degree"] = match.get("overall_degree")
            existing.setdefault("matches", []).append(make_match(match))

    return list(results_dict.values())


def process_polyphonic_results_to_json(polyphonic_result, queries):
    """
    Process the results of synchronised queries and return a json string.

    - polyphonic_result : the result of the polyphonic query (list from `run_query`) ;
    - queries           : the list of *fuzzy* queries (to extract info from them).
    """

    res_dict = process_polyphonic_results_to_dict(polyphonic_result, queries)
    unified_results = unify_polyphonic_results(res_dict)
    return json.dumps(unified_results)

