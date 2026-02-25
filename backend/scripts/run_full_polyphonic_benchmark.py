#!/usr/bin/env python3
"""End-to-end orchestration of the polyphonic benchmark workflow.

The helper wraps the four dedicated scripts and ensures they run in the right
order. It is primarily meant for local runs when a developer wants to rebuild
all assets from scratch.

Example
=======
Execute the full workflow while keeping all artefacts under ``scripts/data``::

    python scripts/run_full_polyphonic_benchmark.py \
        --uri bolt://localhost:7687 --user neo4j --password secret
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import List

DEFAULT_SEQUENCE_LENGTH = 10
DEFAULT_VOICE_COUNT = 3
DEFAULT_SEQUENCE_COUNT = 100

NOTE_SEQUENCE_PATH = Path("scripts/data/note_sequences/pipeline_sequences.json")
QUERIES_ROOT = Path("scripts/data/queries")
MEASUREMENTS_PATH = Path("scripts/data/execution_times/latest.csv")
PLOT_PATH = Path("scripts/data/plots/polyphonic_performance.png")


def parse_arguments() -> argparse.Namespace:
    """Parse CLI arguments for the orchestration helper."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uri", required=True, help="Bolt URI of the Neo4j instance.")
    parser.add_argument("--user", required=True, help="Neo4j user name.")
    parser.add_argument("--password", required=True, help="Neo4j user password.")
    parser.add_argument("--sequence-length", type=int, default=DEFAULT_SEQUENCE_LENGTH, help="Length of the monophonic sequences that compose the polyphonic structures.")
    parser.add_argument("--voices", type=int, default=DEFAULT_VOICE_COUNT, help="Number of voices per polyphonic sequence.")
    parser.add_argument("--num-sequences", type=int, default=DEFAULT_SEQUENCE_COUNT, help="Number of polyphonic sequences to collect before generating queries.")
    parser.add_argument("--queries-lengths", type=int, nargs="*", default=[DEFAULT_SEQUENCE_LENGTH], help="Target lengths used when building queries.")
    parser.add_argument("--queries-voices", type=int, nargs="*", default=[1, 2, 3], help="Voice counts covered when creating queries.")
    parser.add_argument("--default-count", type=int, default=25, help="Default number of queries per combination of length and voice count.")
    parser.add_argument("--target-count", type=int, default=DEFAULT_SEQUENCE_COUNT, help="Number of queries for the (length, voice) pair matching the main parameters.")
    parser.add_argument("--skip-sequence-generation", action="store_true", help="Reuse existing sequences instead of calling the generator.")
    parser.add_argument("--skip-query-generation", action="store_true", help="Reuse existing query definitions instead of regenerating them.")
    parser.add_argument("--skip-execution", action="store_true", help="Skip the execution step and only generate the plot.")
    return parser.parse_args()


def run_command(command: List[str]) -> None:
    """Display and execute a subprocess command."""

    print("→", " ".join(command))
    subprocess.run(command, check=True)


def main() -> None:
    """CLI entry point."""

    args = parse_arguments()
    python = sys.executable

    if not args.skip_sequence_generation:
        run_command(
            [
                python,
                "scripts/generate_polyphonic_sequences.py",
                "--uri",
                args.uri,
                "--user",
                args.user,
                "--password",
                args.password,
                "--sequence-length",
                str(args.sequence_length),
                "--num-voices",
                str(args.voices),
                "--num-sequences",
                str(args.num_sequences),
                "--output",
                NOTE_SEQUENCE_PATH.as_posix(),
            ]
        )

    if not args.skip_query_generation:
        run_command(
            [
                python,
                "scripts/build_polyphonic_queries.py",
                "--sequences",
                NOTE_SEQUENCE_PATH.as_posix(),
                "--output-root",
                QUERIES_ROOT.as_posix(),
                "--lengths",
                *map(str, args.queries_lengths),
                "--voices",
                *map(str, args.queries_voices),
                "--default-count",
                str(args.default_count),
                "--target-length",
                str(args.sequence_length),
                "--target-voices",
                str(args.voices),
                "--target-count",
                str(args.target_count),
            ]
        )

    if not args.skip_execution:
        run_command(
            [
                python,
                "scripts/run_polyphonic_benchmarks.py",
                "--uri",
                args.uri,
                "--user",
                args.user,
                "--password",
                args.password,
                "--queries-root",
                QUERIES_ROOT.as_posix(),
                "--output",
                MEASUREMENTS_PATH.as_posix(),
            ]
        )

    run_command(
        [
            python,
            "scripts/plot_polyphonic_performance.py",
            "--input",
            MEASUREMENTS_PATH.as_posix(),
            "--output",
            PLOT_PATH.as_posix(),
        ]
    )


if __name__ == "__main__":
    main()
