from src.ParserUi import ParserUi
from src.neo4j_connection import load_cypher_file


class RecordingTransaction:
    def __init__(self, executed):
        self.executed = executed

    def run(self, statement):
        self.executed.append(statement)


class RecordingSession:
    def __init__(self, executed):
        self.executed = executed

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute_write(self, func):
        func(RecordingTransaction(self.executed))


class RecordingDriver:
    def __init__(self):
        self.executed = []

    def session(self):
        return RecordingSession(self.executed)


def test_extract_dump_targets_supports_apoc_manifest(tmp_path):
    dump_a = tmp_path / "a.cypher"
    dump_b = tmp_path / "b.cypher"
    dump_a.write_text("CREATE (a:Test {id: 1})\n", encoding="utf-8")
    dump_b.write_text("CREATE (b:Test {id: 2})\n", encoding="utf-8")

    manifest = tmp_path / "load_all.cql"
    manifest.write_text(
        "\n".join(
            [
                "CALL apoc.cypher.runFile('" + str(dump_a) + "', {usePeriodicCommit: 1000});",
                str(dump_b.name),
                "# Comment",  # ignored
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    ui = ParserUi()

    targets = ui._extract_dump_targets(str(manifest))

    assert targets == [str(dump_a.resolve()), str(dump_b.resolve())]


def test_load_cypher_file_streams_and_batches(tmp_path):
    dump = tmp_path / "dump.cypher"
    dump.write_text(
        "\n".join(
            [
                "CREATE (n:Test {id: 1})",
                "",
                "// comment should be ignored",
                "CREATE (n:Test {id: 2})",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    driver = RecordingDriver()

    executed = load_cypher_file(driver, str(dump), batch_size=1)

    assert executed == 2
    assert driver.executed == [
        "CREATE (n:Test {id: 1})",
        "CREATE (n:Test {id: 2})",
    ]
