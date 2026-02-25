#!/usr/bin/env python3
"""Utilities for extracting polyphonic note sequences from Neo4j.

This script queries a Neo4j database to build polyphonic sequences by combining
monophonic paths that share the same length. The resulting structures are saved
as JSON so that subsequent benchmarking steps can reuse them.

Example
=======
Running the command below collects 25 distinct polyphonic sequences made of
three voices and 10 notes per voice and stores them next to the other
pre-computed assets::

    python scripts/generate_polyphonic_sequences.py \
        --uri bolt://localhost:7687 --user neo4j --password secret \
        --sequence-length 10 --num-voices 3 --num-sequences 25

The generated file can then be reused by the query generation script.
"""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass
from itertools import combinations, product
from pathlib import Path
from typing import Dict, List, Tuple

from neo4j import Driver, GraphDatabase

DATA_DIR = Path("scripts/data/note_sequences")
MAX_PATH_SEARCH_RANGE = 64  # Upper bound for [:NEXT*..] traversal length


@dataclass
class SequenceNode:
    """Container for a note node involved in a sequence.

    Attributes
    ----------
    node_id:
        Internal Neo4j identifier of the note.
    source:
        Value of the ``source`` property, used to guarantee sequence uniqueness.
    voice:
        Voice identifier (for example ``"soprano"``).
    order:
        Optional ordering hint that helps with debugging. The script falls back
        to ``0`` when the information is missing.
    """

    node_id: int
    source: str
    voice: str
    order: int

    def to_mapping(self) -> Dict[str, object]:
        """Convert the dataclass into a JSON friendly mapping."""

        return {
            "id": self.node_id,
            "source": self.source,
            "voice": self.voice,
            "order": self.order,
        }


def parse_arguments() -> argparse.Namespace:
    """Parse CLI arguments for the sequence extraction command."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uri", required=True, help="Bolt URI of the Neo4j instance.")
    parser.add_argument("--user", required=True, help="Neo4j user name.")
    parser.add_argument("--password", required=True, help="Neo4j user password.")
    parser.add_argument("--sequence-length", type=int, default=10, help="Number of notes per monophonic sequence.")
    parser.add_argument("--num-voices", type=int, default=3, help="Number of distinct voices that compose each polyphonic sequence.")
    parser.add_argument("--num-sequences", type=int, default=25, help="Number of polyphonic sequences to export.")
    parser.add_argument("--max-per-voice", type=int, default=250, help="Maximum monophonic paths collected per voice before combining them.")
    parser.add_argument("--voice-limit", type=int, default=None, help="Optional cap applied to the number of distinct voices retrieved from the database.")
    parser.add_argument("--output", type=Path, default=None, help="Optional output path. When omitted a descriptive name is generated automatically.")
    return parser.parse_args()


def connect(uri: str, user: str, password: str) -> Driver:
    """Create a Neo4j driver instance."""

    return GraphDatabase.driver(uri, auth=(user, password))


def fetch_available_voices(driver: Driver, limit: int | None = None) -> List[str]:
    """Return the list of voices available in the database.

    The function only considers nodes that expose a ``voice`` property. Results
    are ordered to guarantee deterministic behaviour.
    """

    query = (
        "MATCH (n:Note) "
        "WHERE n.voice IS NOT NULL "
        "RETURN DISTINCT n.voice AS voice "
        "ORDER BY voice"
    )
    with driver.session() as session:
        records = session.run(query)
        voices = [record["voice"] for record in records]
    if limit is not None:
        return voices[:limit]
    return voices


def _sequence_node_from_record(record: Dict[str, object]) -> SequenceNode:
    """Instantiate :class:`SequenceNode` from a Cypher projection."""

    order_hint = record.get("order")
    if isinstance(order_hint, int):
        order = order_hint
    else:
        order = 0
    return SequenceNode(
        node_id=int(record["id"]),
        source=str(record["source"]),
        voice=str(record["voice"]),
        order=order,
    )


def fetch_monophonic_sequences(
    driver: Driver,
    voice: str,
    sequence_length: int,
    max_sequences: int,
) -> List[List[SequenceNode]]:
    """Load monophonic sequences for a specific voice.

    Parameters
    ----------
    driver:
        Active Neo4j driver.
    voice:
        Voice label to filter on.
    sequence_length:
        Number of notes that the resulting paths must contain.
    max_sequences:
        Safety cap that avoids loading too many combinations per voice.
    """

    sequences: List[List[SequenceNode]] = []
    with driver.session() as session:
        if sequence_length <= 1:
            query = (
                "MATCH (n:Note {voice: $voice}) "
                "WHERE n.source IS NOT NULL "
                "RETURN {id: id(n), source: n.source, voice: n.voice, order: coalesce(n.order, 0)} AS node "
                "LIMIT $limit"
            )
            records = session.run(query, voice=voice, limit=max_sequences)
            for record in records:
                node_mapping = record["node"]
                sequences.append([_sequence_node_from_record(node_mapping)])
            return sequences

        relationship_count = sequence_length - 1
        traversal_bound = max(relationship_count, 1)
        query = (
            f"MATCH path=(start:Note {{voice: $voice}})-[:NEXT*1..{min(traversal_bound, MAX_PATH_SEARCH_RANGE)}]->"
            "(end:Note {voice: $voice}) "
            "WHERE length(path) = $relationship_count "
            "  AND ALL(node IN nodes(path) WHERE node.source IS NOT NULL) "
            "RETURN [node IN nodes(path) | {id: id(node), source: node.source, voice: node.voice, order: coalesce(node.order, coalesce(node.position, 0))}] AS sequence "
            "LIMIT $limit"
        )
        records = session.run(
            query,
            voice=voice,
            relationship_count=relationship_count,
            limit=max_sequences,
        )
        for record in records:
            node_mappings = record["sequence"]
            sequences.append([_sequence_node_from_record(mapping) for mapping in node_mappings])
    return sequences


def compose_polyphonic_sequences(
    monophonic_sequences: Dict[str, List[List[SequenceNode]]],
    voice_count: int,
    limit: int,
) -> List[Dict[str, object]]:
    """Combine monophonic sequences into polyphonic structures.

    The function iterates over the cartesian product of monophonic paths for
    every ``voice_count``-sized combination of voices. Two results are
    considered identical when the concatenated list of ``source`` values is the
    same, which implements the "distinct by source" requirement from the
    specification.
    """

    available_voices = [voice for voice, paths in monophonic_sequences.items() if paths]
    random.shuffle(available_voices)
    unique_signatures: set[Tuple[str, ...]] = set()
    sequences: List[Dict[str, object]] = []

    for voice_group in combinations(available_voices, voice_count):
        path_sets = [monophonic_sequences[voice] for voice in voice_group]
        # Shuffle to avoid always taking the same heads in deterministic order.
        for paths in path_sets:
            random.shuffle(paths)

        for candidate_paths in product(*path_sets):
            lengths = {len(path) for path in candidate_paths}
            if len(lengths) != 1:
                continue
            flattened_sources = tuple(
                node.source for path in candidate_paths for node in path
            )
            if flattened_sources in unique_signatures:
                continue
            unique_signatures.add(flattened_sources)
            sequences.append(
                {
                    "length": lengths.pop(),
                    "voices": [
                        {
                            "voice": voice,
                            "nodes": [node.to_mapping() for node in path],
                        }
                        for voice, path in zip(voice_group, candidate_paths)
                    ],
                }
            )
            if len(sequences) >= limit:
                return sequences
    return sequences


def store_sequences(output_path: Path, payload: Dict[str, object]) -> None:
    """Persist the generated sequences to disk."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)


def main() -> None:
    """Entry point for the CLI utility."""

    args = parse_arguments()
    driver = connect(args.uri, args.user, args.password)

    try:
        voices = fetch_available_voices(driver, args.voice_limit)
        if not voices:
            raise RuntimeError("No voices found in the database. Ensure notes expose a 'voice' property.")

        monophonic_sequences: Dict[str, List[List[SequenceNode]]] = {}
        for voice in voices:
            monophonic_sequences[voice] = fetch_monophonic_sequences(
                driver,
                voice=voice,
                sequence_length=args.sequence_length,
                max_sequences=args.max_per_voice,
            )

        sequences = compose_polyphonic_sequences(
            monophonic_sequences,
            voice_count=args.num_voices,
            limit=args.num_sequences,
        )
        if not sequences:
            raise RuntimeError(
                "Unable to combine monophonic paths into polyphonic sequences. "
                "Consider relaxing the parameters or verifying the dataset."
            )

        output_path = (
            args.output
            if args.output is not None
            else DATA_DIR
            / f"polyphonic_len{args.sequence_length}_voices{args.num_voices}_count{len(sequences)}.json"
        )
        metadata = {
            "sequence_length": args.sequence_length,
            "voice_count": args.num_voices,
            "requested_sequences": args.num_sequences,
            "collected_sequences": len(sequences),
            "voices": voices,
        }
        store_sequences(output_path, {"metadata": metadata, "sequences": sequences})
        print(f"Stored {len(sequences)} sequences in {output_path}")
    finally:
        driver.close()


if __name__ == "__main__":
    main()
