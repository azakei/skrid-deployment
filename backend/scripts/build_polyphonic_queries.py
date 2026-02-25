#!/usr/bin/env python3
"""Convert stored sequences into ready-to-run query definitions.

The script reads the JSON payload produced by ``generate_polyphonic_sequences``
and writes one file per query in a hierarchy that reflects the voice count and
sequence length. Each output file contains a Cypher statement as well as the
parameters required to run it.

Example
=======
Generate a full 1D/2D grid of query definitions from precomputed sequences::

    python scripts/build_polyphonic_queries.py \
        --sequences scripts/data/note_sequences/polyphonic_len10_voices3_count25.json \
        --output-root scripts/data/queries \
        --lengths 6 8 10 --voices 1 2 3
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Mapping, MutableMapping, Sequence, Tuple

SequenceRecord = MutableMapping[str, object]
VoiceEntry = Mapping[str, object]

DEFAULT_TARGET_LENGTH = 10
DEFAULT_TARGET_VOICES = 3
DEFAULT_TARGET_COUNT = 100


def parse_arguments() -> argparse.Namespace:
    """Parse the CLI arguments for the query builder."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sequences", type=Path, required=True, help="Path to the JSON file that stores the collected sequences.")
    parser.add_argument("--output-root", type=Path, default=Path("scripts/data/queries"), help="Directory where query files are stored.")
    parser.add_argument("--lengths", type=int, nargs="*", default=[DEFAULT_TARGET_LENGTH], help="Sequence lengths to generate queries for.")
    parser.add_argument("--voices", type=int, nargs="*", default=[1, 2, 3], help="Voice counts considered when generating queries.")
    parser.add_argument("--default-count", type=int, default=25, help="Default number of queries per combination of length and voice count.")
    parser.add_argument("--target-length", type=int, default=DEFAULT_TARGET_LENGTH, help="Length that should receive the dedicated target count.")
    parser.add_argument("--target-voices", type=int, default=DEFAULT_TARGET_VOICES, help="Voice count that should receive the dedicated target count.")
    parser.add_argument("--target-count", type=int, default=DEFAULT_TARGET_COUNT, help="Number of queries generated for the target length/voice combination.")
    return parser.parse_args()


def load_sequences(path: Path) -> List[SequenceRecord]:
    """Load the polyphonic sequences from disk."""

    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    return list(payload.get("sequences", []))


def trim_voice_nodes(voice: VoiceEntry, length: int) -> VoiceEntry:
    """Return a voice entry limited to ``length`` nodes."""

    nodes: Sequence[Mapping[str, object]] = voice["nodes"]  # type: ignore[index]
    if len(nodes) < length:
        raise ValueError("Voice does not contain enough notes to satisfy the requested length.")
    trimmed_nodes = list(nodes[:length])
    return {"voice": voice["voice"], "nodes": trimmed_nodes}


def build_query_for_combination(voices: Sequence[VoiceEntry]) -> Tuple[str, Dict[str, object]]:
    """Create a Cypher statement that matches the provided voices."""

    length = len(next(iter(voices))["nodes"])  # type: ignore[index]
    relationship_count = max(length - 1, 0)
    max_traversal = max(relationship_count, 1)

    match_clauses: List[str] = []
    return_parts: List[str] = []
    parameters: Dict[str, object] = {}

    for index, voice in enumerate(voices):
        voice_key = f"voice_{index}"
        sources_key = f"sources_{index}"
        path_name = f"path{index}"
        voice_name = voice["voice"]
        nodes = voice["nodes"]  # type: ignore[index]
        sources = [node["source"] for node in nodes]

        parameters[voice_key] = voice_name
        parameters[sources_key] = sources
        if relationship_count > 0:
            parameters.setdefault("relationship_count", relationship_count)

        if relationship_count == 0:
            match_clause = f"MATCH {path_name}=(start{index}:Note {{voice: ${voice_key}}})"
            where_conditions = [
                f"start{index}.source IS NOT NULL",
                f"start{index}.source = $sources_{index}[0]",
            ]
        else:
            match_clause = (
                f"MATCH {path_name}=(start{index}:Note {{voice: ${voice_key}}})"
                f"-[:NEXT*1..{max_traversal}]->(end{index}:Note {{voice: ${voice_key}}})"
            )
            where_conditions = [
                f"length({path_name}) = $relationship_count",
                f"ALL(node IN nodes({path_name}) WHERE node.source IS NOT NULL)",
                f"[node IN nodes({path_name}) | node.source] = ${sources_key}",
            ]

        if where_conditions:
            match_clause += "\nWHERE " + " AND ".join(where_conditions)
        match_clauses.append(match_clause)

        return_parts.append(
            "{"
            f"voice: ${voice_key}, "
            f"sources: ${sources_key}, "
            f"nodeIds: [node IN nodes({path_name}) | id(node)]"
            "}"
            f" AS voice_{index}"
        )

    query = "\n".join(match_clauses) + "\nRETURN " + ", ".join(return_parts)
    return query, parameters


def determine_target_count(length: int, voices: int, args: argparse.Namespace) -> int:
    """Return the expected number of queries for the provided combination."""

    if length == args.target_length and voices == args.target_voices:
        return args.target_count
    return args.default_count


def write_query_file(directory: Path, name: str, payload: Dict[str, object]) -> None:
    """Persist a query definition as JSON."""

    directory.mkdir(parents=True, exist_ok=True)
    output_path = directory / f"{name}.json"
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)


def generate_queries(args: argparse.Namespace) -> None:
    """Entry point for the generation workflow."""

    sequences = load_sequences(args.sequences)
    if not sequences:
        raise RuntimeError("No sequences available. Run generate_polyphonic_sequences first.")

    lengths = sorted(set(args.lengths))
    voices_range = sorted(set(args.voices))

    counters: Dict[Tuple[int, int], int] = {}

    for sequence_index, sequence in enumerate(sequences):
        available_voices: Sequence[VoiceEntry] = sequence["voices"]  # type: ignore[index]
        for voices_count in voices_range:
            if len(available_voices) < voices_count:
                continue
            voice_slices = available_voices[:voices_count]
            for length in lengths:
                try:
                    trimmed = [trim_voice_nodes(voice, length) for voice in voice_slices]
                except ValueError:
                    continue

                combination_key = (length, voices_count)
                max_queries = determine_target_count(length, voices_count, args)
                if counters.get(combination_key, 0) >= max_queries:
                    continue

                query, parameters = build_query_for_combination(trimmed)
                directory = args.output_root / f"voices_{voices_count}" / f"length_{length}"
                query_name = f"query_{counters.get(combination_key, 0):04d}"
                write_query_file(
                    directory,
                    query_name,
                    {
                        "metadata": {
                            "sequence_index": sequence_index,
                            "length": length,
                            "voices": voices_count,
                        },
                        "query": query,
                        "parameters": parameters,
                    },
                )
                counters[combination_key] = counters.get(combination_key, 0) + 1

    print("Generated query definitions for the following combinations:")
    for (length, voices_count), total in sorted(counters.items()):
        print(f"  - length={length}, voices={voices_count}: {total} queries")


def main() -> None:
    """CLI entry point."""

    args = parse_arguments()
    generate_queries(args)


if __name__ == "__main__":
    main()
