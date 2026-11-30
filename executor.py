
import argparse
import json
import re
import shutil
import subprocess

from pathlib import Path
from collections import Counter
from itertools import islice

import pandas as pd


HEADERS = [
    "FilePath",
    "DefaultSeverity",
    "RULEID",
    "COUNT"
]

NO_NAME_DIFF = "NO DIFFERENCES IN REGARDS TO ELEMENT NAMES"

NO_REQ_DIFF = "NO DIFFERENCES IN REGARDS TO ELEMENT REQUIREMENTS"

NO_DIFF = "NO DIFFERENCES FOUND"

NO_MAPPING = "NO MAPPING FOUND"


# Function 1: Load the comparison reports
def load_difference_files(file1, file2):
    documents = []

    for filename in (file1, file2):
        path = Path(filename)

        if not path.is_file():
            raise FileNotFoundError(
                f"File not found: {path}"
            )

        if path.suffix.lower() != ".txt":
            raise ValueError(
                "Input must be a text file."
            )

        lines = [
            line.strip()
            for line in path.read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]

        documents.append(lines)

    names = [
        line for line in documents[0]
        if line != NO_NAME_DIFF
    ]

    requirements = [
        line for line in documents[1]
        if line != NO_REQ_DIFF
    ]

    return names, requirements


# Function 2: Map CIS differences to Hadolint rules
def map_hadolint_rules(
    names,
    requirements,
    output_file="outputs/hadolint_rules.txt"
):
    mapping = {
        "DL3002": [
            r"non[- ]root user",
            r"run as root",
            r"root user",
            r"create a user for the container",
            r"user for the container"
        ],

        "DL3006": [
            r"pin.*base image",
            r"base image.*version",
            r"image.*explicit tag"
        ],

        "DL3007": [
            r"latest tag",
            r"latest image",
            r"latest version.*base image"
        ],

        "DL3008": [
            r"pin.*apt",
            r"apt-get.*version"
        ],

        "DL3013": [
            r"pin.*pip",
            r"pip.*version"
        ],

        "DL3018": [
            r"pin.*apk",
            r"apk.*version"
        ],

        "DL3020": [
            r"copy instead of add",
            r"copy.*add",
            r"add instruction"
        ],

        "DL3025": [
            r"exec form",
            r"json form.*entrypoint",
            r"json form.*cmd"
        ],

        "DL3026": [
            r"trusted base image",
            r"trusted registry",
            r"trusted registries",
            r"trusted registr",
            r"trusted image"
        ],

        "DL3045": [
            r"copy.*absolute path",
            r"copy.*workdir"
        ],

        "DL3059": [
            r"consecutive run instructions"
        ],

        "DL4006": [
            r"pipefail"
        ]
    }

    rules = set()

    if not names and not requirements:
        content = NO_DIFF

    else:
        for difference in names + requirements:
            text = difference.casefold()

            # Host and daemon requirements cannot be
            # directly checked through a Dockerfile.
            if re.search(
                r"docker daemon|auditctl|auditd|"
                r"/etc/docker|/var/lib/docker|"
                r"/run/containerd|management plane",
                text
            ):
                continue

            for rule, patterns in mapping.items():
                if any(
                    re.search(pattern, text)
                    for pattern in patterns
                ):
                    rules.add(rule)

        if rules:
            content = "\n".join(sorted(rules))
        else:
            content = NO_MAPPING

    output = Path(output_file)

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    output.write_text(
        content + "\n",
        encoding="utf-8"
    )

    print(f"Rule mapping: {content}")
    print(f"Saved: {output}")

    return sorted(rules)


# Helper: Identify Dockerfiles
def find_dockerfiles(directory):
    for path in Path(directory).rglob("*"):
        if not path.is_file():
            continue

        name = path.name.casefold()

        if (
            name == "dockerfile"
            or name.endswith(".dockerfile")
            or name.startswith("dockerfile.")
        ):
            yield path


# Helper: Divide paths into batches
def create_batches(paths, batch_size):
    iterator = iter(paths)

    while True:
        batch = list(
            islice(iterator, batch_size)
        )

        if not batch:
            break

        yield batch


def run_safe_batch(runner, command, files, error_log):
    full_command = command + files

    result = runner(
        full_command,
        capture_output=True,
        text=True
    )

    if result.returncode == 0:
        try:
            findings = json.loads(result.stdout or "[]")

            if isinstance(findings, list):
                return findings

        except json.JSONDecodeError:
            pass

    # Split failed batches to isolate problematic files
    if len(files) > 1:
        middle = len(files) // 2

        return (
            run_safe_batch(
                runner, command,
                files[:middle], error_log
            )
            +
            run_safe_batch(
                runner, command,
                files[middle:], error_log
            )
        )

    # Record individual files that cannot be analyzed
    error_log = Path(error_log)
    error_log.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with error_log.open("a", encoding="utf-8") as file:
        file.write(
            f"Failed Dockerfile: {files[0]}\n"
            f"Error: {result.stderr}\n"
            f"{'=' * 60}\n"
        )

    print(
        f"Warning: Skipping failed Dockerfile: {files[0]}",
        flush=True
    )

    return []

# Function 3: Execute Hadolint
def execute_hadolint(
    dockerfile_directory,
    rules_file,
    limit=None,
    batch_size=200,
    runner=None
):
    directory = Path(
        dockerfile_directory
    ).resolve()

    if not directory.is_dir():
        raise FileNotFoundError(
            f"Dataset not found: {directory}"
        )

    if batch_size < 1:
        raise ValueError(
            "Batch size must be positive."
        )

    if limit is not None and limit < 1:
        raise ValueError(
            "Limit must be positive."
        )

    rule_content = Path(rules_file).read_text(
        encoding="utf-8"
    ).strip()

    if rule_content in (NO_DIFF, NO_MAPPING):
        selected_rules = None

    else:
        selected_rules = set(
            rule_content.splitlines()
        )

        if not selected_rules or not all(
            re.fullmatch(
                r"(DL|SC)\d+",
                rule
            )
            for rule in selected_rules
        ):
            raise ValueError(
                "Invalid Hadolint rule file."
            )

    runner = runner or subprocess.run

    paths = find_dockerfiles(directory)

    if limit is not None:
        paths = islice(paths, limit)

    native = shutil.which("hadolint")

    counts = Counter()

    processed = 0

    for batch in create_batches(
        paths,
        batch_size
    ):
        if native:
            command = [
                native,
                "--format", "json",
                "--no-fail",
                "--disable-ignore-pragma"
            ]

            command.extend(
                str(path) for path in batch
            )

        else:
            command = [
                "docker", "run", "--rm",
                "--network", "none",
                "-v", f"{directory}:/data:ro",
                "hadolint/hadolint",
                "hadolint",
                "--format", "json",
                "--no-fail",
                "--disable-ignore-pragma"
            ]

            command.extend(
                "/data/" + path.relative_to(
                    directory
                ).as_posix()
                for path in batch
            )

        file_arguments = command[-len(batch):]
        base_command = command[:-len(batch)]

        findings = run_safe_batch(
            runner,
            base_command,
            file_arguments,
            Path(rules_file).parent / "hadolint_errors.txt"
        )

        for finding in findings:
            rule = finding.get("code")

            if not rule:
                continue

            if (
                selected_rules is not None
                and rule not in selected_rules
            ):
                continue

            filepath = finding.get(
                "file", ""
            )

            if filepath.startswith("/data/"):
                filepath = filepath[6:]

            else:
                try:
                    filepath = str(
                        Path(filepath).relative_to(
                            directory
                        )
                    )
                except ValueError:
                    pass

            severity = finding.get(
                "level",
                "unknown"
            )

            counts[
                (
                    filepath,
                    severity,
                    rule
                )
            ] += 1

        processed += len(batch)

        print(
            f"Processed {processed:,} Dockerfiles",
            flush=True
        )

    if processed == 0:
        raise ValueError(
            "No Dockerfiles found in dataset."
        )

    rows = [
        (
            filepath,
            severity,
            rule,
            count
        )

        for (
            filepath,
            severity,
            rule
        ), count in counts.items()
    ]

    dataframe = pd.DataFrame(
        rows,
        columns=HEADERS
    )
    total_violations = sum(counts.values())

    del rows
    del counts

    dataframe["DefaultSeverity"] = (
        dataframe["DefaultSeverity"].astype("category")
    )

    dataframe["RULEID"] = (
        dataframe["RULEID"].astype("category")
    )

    dataframe["FilePath"] = (
        dataframe["FilePath"].astype("category")
    )

    dataframe["COUNT"] = (
        dataframe["COUNT"].astype("int32")
    )

    dataframe = dataframe.sort_values(
        by=["FilePath", "RULEID"]
    ).reset_index(drop=True)

    print(
        f"\nTotal Dockerfiles scanned: "
        f"{processed:,}"
    )

    print(
        f"Total matching violations: "
        f"{total_violations:,}"
    )

    return dataframe


# Function 4: Generate CSV report
def generate_csv(
    dataframe,
    output_file="outputs/hadolint_results.csv"
):
    if not all(
        header in dataframe.columns
        for header in HEADERS
    ):
        raise ValueError(
            "DataFrame is missing required columns."
        )

    output = Path(output_file)

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    dataframe[HEADERS].to_csv(
        output,
        index=False
    )

    print(f"Saved: {output}")

    return output


# Run executor independently
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Map CIS changes and run Hadolint."
    )

    parser.add_argument("names_file")
    parser.add_argument("requirements_file")
    parser.add_argument("dataset")

    parser.add_argument(
        "--output",
        default="outputs"
    )

    parser.add_argument(
        "--limit",
        type=int
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=200
    )

    args = parser.parse_args()

    output = Path(args.output)

    output.mkdir(
        parents=True,
        exist_ok=True
    )

    names, requirements = load_difference_files(
        args.names_file,
        args.requirements_file
    )

    rules_file = output / "hadolint_rules.txt"

    map_hadolint_rules(
        names,
        requirements,
        rules_file
    )

    dataframe = execute_hadolint(
        args.dataset,
        rules_file,
        limit=args.limit,
        batch_size=args.batch_size
    )

    generate_csv(
        dataframe,
        output / "hadolint_results.csv"
    )

    print("\nExecution complete.")
