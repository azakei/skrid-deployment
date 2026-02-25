#!/usr/bin/env python3
"""Execute the generated queries and record their performance.

The script loads each query definition stored by
``build_polyphonic_queries.py`` and executes it against Neo4j while using the
existing :class:`PerformanceLogger`. Execution times are exported as CSV for
later analysis.

Example
=======
Run all query definitions stored under ``scripts/data/queries`` and persist the
results as ``scripts/data/execution_times/latest.csv``::

    python scripts/run_polyphonic_benchmarks.py \
        --uri bolt://localhost:7687 --user neo4j --password secret
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, List, Sequence

from neo4j import Driver, GraphDatabase

from performance_logger import PerformanceLogger

DATA_DIR = Path("scripts/data/execution_times")


@dataclass
class QueryDefinition:
    """Representation of a stored query."""

    path: Path
    query: str
    parameters: Dict[str, object]
    metadata: Dict[str, object]


@dataclass
class Measurement:
    """Container for execution results."""

    query_path: Path
    length: int
    voices: int
    execution_time: float
    total_records: int


def parse_arguments() -> argparse.Namespace:
    """Parse CLI arguments for the benchmark runner."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uri", required=True, help="Bolt URI of the Neo4j instance.")
    parser.add_argument("--user", required=True, help="Neo4j user name.")
    parser.add_argument("--password", required=True, help="Neo4j user password.")
    parser.add_argument("--queries-root", type=Path, default=Path("scripts/data/queries"), help="Directory that contains the query definitions.")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "latest.csv", help="Destination CSV file for the execution times.")
    return parser.parse_args()


def connect(uri: str, user: str, password: str) -> Driver:
    """Create a Neo4j driver instance."""

    return GraphDatabase.driver(uri, auth=(user, password))


def iter_query_files(root: Path) -> Iterator[Path]:
    """Yield every JSON file that stores a query definition."""

    for path in sorted(root.rglob("*.json")):
        if path.is_file():
            yield path


def load_query_definition(path: Path) -> QueryDefinition:
    """Load a query definition from disk."""

    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    return QueryDefinition(
        path=path,
        query=str(payload["query"]),
        parameters=dict(payload.get("parameters", {})),
        metadata=dict(payload.get("metadata", {})),
    )


def execute_query(driver: Driver, definition: QueryDefinition, logger: PerformanceLogger) -> Measurement:
    """Run a query definition and measure its execution time."""

    with driver.session() as session:
        segment_name = f"query_total_{definition.path.stem}"
        logger.start(segment_name)
        start = time.perf_counter()
        result = session.run(definition.query, **definition.parameters)
        records = [record.data() for record in result]
        # Sorting the records mimics the real-world workflow where results are ranked
        # before being returned to the caller.
        _ = sorted(records, key=lambda item: json.dumps(item, sort_keys=True))
        elapsed = time.perf_counter() - start
        logger.end(segment_name)

    metadata = definition.metadata
    length = int(metadata.get("length", 0))
    voices = int(metadata.get("voices", 0))
    return Measurement(
        query_path=definition.path,
        length=length,
        voices=voices,
        execution_time=elapsed,
        total_records=len(records),
    )


def persist_measurements(output: Path, measurements: Sequence[Measurement]) -> None:
    """Store execution times in CSV format."""

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["query_path", "length", "voices", "execution_time", "total_records"])
        for measurement in measurements:
            writer.writerow(
                [
                    measurement.query_path.as_posix(),
                    measurement.length,
                    measurement.voices,
                    f"{measurement.execution_time:.6f}",
                    measurement.total_records,
                ]
            )


def run_benchmarks(args: argparse.Namespace) -> None:
    """Execute all queries found under the provided directory."""

    logger = PerformanceLogger()
    driver = connect(args.uri, args.user, args.password)
    measurements: List[Measurement] = []

    try:
        for path in iter_query_files(args.queries_root):
            definition = load_query_definition(path)
            measurement = execute_query(driver, definition, logger)
            measurements.append(measurement)
        if measurements:
            persist_measurements(args.output, measurements)
            logger.save()
            print(f"Stored {len(measurements)} measurements in {args.output}")
        else:
            print("No query definitions found. Nothing to execute.")
    finally:
        driver.close()


def main() -> None:
    """CLI entry point."""

    args = parse_arguments()
    run_benchmarks(args)


if __name__ == "__main__":
    main()
