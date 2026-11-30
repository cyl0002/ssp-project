
import json
from types import SimpleNamespace

import pandas as pd

from executor import (
    load_difference_files,
    map_hadolint_rules,
    execute_hadolint,
    generate_csv
)


# Test 1: Load comparison reports
def test_load_difference_files(tmp_path):
    names_file = tmp_path / "names.txt"
    requirements_file = tmp_path / "requirements.txt"

    names_file.write_text("container user\n")

    requirements_file.write_text(
        "container user,do not run as root\n"
    )

    names, requirements = load_difference_files(
        names_file,
        requirements_file
    )

    assert names == ["container user"]

    assert requirements == [
        "container user,do not run as root"
    ]


# Test 2: Map differences to rules
def test_map_hadolint_rules(tmp_path):
    output = tmp_path / "rules.txt"

    rules = map_hadolint_rules(
        ["container user"],
        ["container user,do not run as root"],
        output
    )

    assert "DL3002" in rules
    assert "DL3002" in output.read_text()

    # No differences
    rules = map_hadolint_rules(
        [],
        [],
        output
    )

    assert rules == []

    assert output.read_text().strip() == (
        "NO DIFFERENCES FOUND"
    )

    # Differences without matching rules
    rules = map_hadolint_rules(
        ["docker daemon auditing"],
        ["configure docker daemon auditing"],
        output
    )

    assert rules == []

    assert output.read_text().strip() == (
        "NO MAPPING FOUND"
    )


# Test 3: Run Hadolint and collect results
def test_execute_hadolint(tmp_path):
    dataset = tmp_path / "dockerfiles"
    dataset.mkdir()

    dockerfile = dataset / "test.Dockerfile"

    dockerfile.write_text(
        "FROM ubuntu:latest\n"
    )

    rules_file = tmp_path / "rules.txt"
    rules_file.write_text("DL3007\n")

    def mock_runner(command, **kwargs):
        findings = [
            {
                "file": str(dockerfile),
                "level": "warning",
                "code": "DL3007"
            },
            {
                "file": str(dockerfile),
                "level": "warning",
                "code": "DL3007"
            },
            {
                "file": str(dockerfile),
                "level": "info",
                "code": "DL3006"
            }
        ]

        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps(findings),
            stderr=""
        )

    dataframe = execute_hadolint(
        dataset,
        rules_file,
        runner=mock_runner
    )

    assert isinstance(
        dataframe,
        pd.DataFrame
    )

    assert len(dataframe) == 1

    assert dataframe.iloc[0]["RULEID"] == (
        "DL3007"
    )

    assert dataframe.iloc[0]["COUNT"] == 2

    # Verify all-rules behavior
    rules_file.write_text(
        "NO MAPPING FOUND\n"
    )

    dataframe = execute_hadolint(
        dataset,
        rules_file,
        runner=mock_runner
    )

    assert len(dataframe) == 2


# Test 4: Generate CSV output
def test_generate_csv(tmp_path):
    dataframe = pd.DataFrame(
        [
            {
                "FilePath": "test.Dockerfile",
                "DefaultSeverity": "warning",
                "RULEID": "DL3007",
                "COUNT": 2
            }
        ]
    )

    output = tmp_path / "results.csv"

    generate_csv(
        dataframe,
        output
    )

    assert output.exists()

    result = pd.read_csv(output)

    assert list(result.columns) == [
        "FilePath",
        "DefaultSeverity",
        "RULEID",
        "COUNT"
    ]

    assert result.iloc[0]["COUNT"] == 2

    assert result.iloc[0]["RULEID"] == (
        "DL3007"
    )
