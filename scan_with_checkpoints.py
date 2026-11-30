
import csv
import json
import sqlite3
import shutil
import subprocess

from pathlib import Path
from collections import Counter

from executor import (
    find_dockerfiles,
    create_batches
)


DATASET = Path("dockerfiles").resolve()
OUTPUT = Path("outputs")

DATABASE = OUTPUT / "hadolint_checkpoint.db"
CSV_FILE = OUTPUT / "hadolint_results.csv"
ERROR_FILE = OUTPUT / "hadolint_errors.txt"
RULES_FILE = OUTPUT / "hadolint_rules.txt"

BATCH_SIZE = 200


def scan_batch(command, paths):
    result = subprocess.run(
        command + paths,
        capture_output=True,
        text=True
    )

    if result.returncode == 0:
        try:
            findings = json.loads(result.stdout or "[]")

            if isinstance(findings, list):
                return findings, []

        except json.JSONDecodeError:
            pass

    # Divide failed batches into smaller batches
    if len(paths) > 1:
        middle = len(paths) // 2

        findings1, errors1 = scan_batch(
            command, paths[:middle]
        )

        findings2, errors2 = scan_batch(
            command, paths[middle:]
        )

        return (
            findings1 + findings2,
            errors1 + errors2
        )

    print(
        f"Warning: Failed Dockerfile: {paths[0]}",
        flush=True
    )

    error = result.stderr or "Invalid Hadolint output"

    return [], [(paths[0], error)]


def initialize_database(connection):
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS metadata (
            key TEXT PRIMARY KEY,
            value TEXT
        );

        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY,
            path TEXT UNIQUE
        );

        CREATE TABLE IF NOT EXISTS completed_batches (
            batch_id INTEGER PRIMARY KEY,
            file_count INTEGER,
            failed_count INTEGER
        );

        CREATE TABLE IF NOT EXISTS findings (
            filepath TEXT,
            severity TEXT,
            rule TEXT,
            count INTEGER
        );

        CREATE TABLE IF NOT EXISTS errors (
            filepath TEXT,
            message TEXT
        );
    """)

    connection.commit()


def export_results(connection):
    temporary_csv = CSV_FILE.with_suffix(".csv.tmp")

    with temporary_csv.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "FilePath",
            "DefaultSeverity",
            "RULEID",
            "COUNT"
        ])

        cursor = connection.execute("""
            SELECT filepath, severity, rule, count
            FROM findings
        """)

        writer.writerows(cursor)

    temporary_csv.replace(CSV_FILE)

    with ERROR_FILE.open(
        "w", encoding="utf-8"
    ) as file:

        for path, message in connection.execute(
            "SELECT filepath, message FROM errors"
        ):
            file.write(
                f"Failed Dockerfile: {path}\n"
                f"Error: {message}\n"
                f"{'=' * 60}\n"
            )

    print(f"Saved: {CSV_FILE}")
    print(f"Saved: {ERROR_FILE}")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    hadolint = shutil.which("hadolint")

    if not hadolint:
        raise RuntimeError(
            "Native Hadolint is not installed or not in PATH."
        )

    if not DATASET.is_dir():
        raise FileNotFoundError(DATASET)

    rule_content = RULES_FILE.read_text().strip()

    if rule_content in (
        "NO MAPPING FOUND",
        "NO DIFFERENCES FOUND"
    ):
        selected_rules = None

    else:
        selected_rules = set(rule_content.splitlines())

    version = subprocess.check_output(
        [hadolint, "--version"],
        text=True
    ).strip()

    configuration = json.dumps({
        "dataset": str(DATASET),
        "rules": rule_content,
        "batch_size": BATCH_SIZE,
        "hadolint_version": version
    }, sort_keys=True)

    command = [
        hadolint,
        "--format", "json",
        "--no-fail",
        "--disable-ignore-pragma"
    ]

    connection = sqlite3.connect(DATABASE)

    try:
        initialize_database(connection)

        saved = connection.execute(
            "SELECT value FROM metadata "
            "WHERE key = 'configuration'"
        ).fetchone()

        if saved is not None:
            if saved[0] != configuration:
                raise RuntimeError(
                    "Checkpoint configuration changed. "
                    "Use the original dataset, rules, "
                    "batch size, and Hadolint version."
                )

            print("Using existing dataset manifest.")

        else:
            print(
                "Creating dataset manifest...",
                flush=True
            )

            with connection:
                connection.execute(
                    "DELETE FROM files"
                )

                connection.executemany(
                    "INSERT INTO files (path) VALUES (?)",
                    (
                        (str(path),)
                        for path in find_dockerfiles(DATASET)
                    )
                )

                connection.execute(
                    "INSERT INTO metadata VALUES (?, ?)",
                    ("configuration", configuration)
                )

        total = connection.execute(
            "SELECT COUNT(*) FROM files"
        ).fetchone()[0]

        if total == 0:
            raise RuntimeError(
                "No Dockerfiles found."
            )

        completed = {
            row[0]
            for row in connection.execute(
                "SELECT batch_id FROM completed_batches"
            )
        }

        processed = connection.execute("""
            SELECT COALESCE(SUM(file_count), 0)
            FROM completed_batches
        """).fetchone()[0]

        print(f"Hadolint version: {version}")
        print(f"Total Dockerfiles: {total:,}")
        print(f"Previously processed: {processed:,}")
        print(f"Completed batches: {len(completed):,}")

        paths = (
            row[0]
            for row in connection.execute(
                "SELECT path FROM files ORDER BY id"
            )
        )

        for batch_id, batch in enumerate(
            create_batches(paths, BATCH_SIZE)
        ):
            if batch_id in completed:
                continue

            findings, errors = scan_batch(
                command,
                batch
            )

            if len(errors) == len(batch):
                raise RuntimeError(
                    "Entire batch failed. "
                    "Check Hadolint before resuming."
                )

            counts = Counter()

            for finding in findings:
                rule = finding.get("code")

                if not rule:
                    continue

                if (
                    selected_rules is not None
                    and rule not in selected_rules
                ):
                    continue

                filepath = finding.get("file", "")

                try:
                    filepath = str(
                        Path(filepath).relative_to(DATASET)
                    )
                except ValueError:
                    pass

                severity = finding.get(
                    "level", "unknown"
                )

                counts[
                    (filepath, severity, rule)
                ] += 1

            rows = [
                (filepath, severity, rule, count)
                for (
                    filepath,
                    severity,
                    rule
                ), count in counts.items()
            ]

            # Save results and checkpoint atomically
            with connection:
                connection.executemany(
                    "INSERT INTO findings VALUES (?, ?, ?, ?)",
                    rows
                )

                connection.executemany(
                    "INSERT INTO errors VALUES (?, ?)",
                    errors
                )

                connection.execute(
                    "INSERT INTO completed_batches "
                    "VALUES (?, ?, ?)",
                    (
                        batch_id,
                        len(batch),
                        len(errors)
                    )
                )

            processed += len(batch)

            print(
                f"Processed {processed:,}/{total:,} "
                f"Dockerfiles "
                f"({processed / total * 100:.2f}%) "
                f"- checkpoint saved",
                flush=True
            )

        failed = connection.execute("""
            SELECT COALESCE(SUM(failed_count), 0)
            FROM completed_batches
        """).fetchone()[0]

        violations = connection.execute("""
            SELECT COALESCE(SUM(count), 0)
            FROM findings
        """).fetchone()[0]

        export_results(connection)

        print("\n" + "=" * 50)
        print("FULL DATASET SCAN COMPLETE")
        print("=" * 50)

        print(f"Attempted: {processed:,}")
        print(f"Successfully analyzed: {processed - failed:,}")
        print(f"Failed Dockerfiles: {failed:,}")
        print(f"Total violations: {violations:,}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
