
import pytest
import yaml

from comparator import (
    load_yaml_files,
    compare_element_names,
    compare_requirements
)


# Test 1: Load two YAML files
def test_load_yaml_files(tmp_path):
    file1 = tmp_path / "version1.yaml"
    file2 = tmp_path / "version2.yaml"

    data1 = {
        "element1": {
            "name": "Docker User",
            "requirements": ["Do not run as root"]
        }
    }

    data2 = {
        "element1": {
            "name": "Docker User",
            "requirements": ["Use a non-root user"]
        }
    }

    file1.write_text(yaml.safe_dump(data1))
    file2.write_text(yaml.safe_dump(data2))

    result1, result2 = load_yaml_files(file1, file2)

    assert "docker user" in result1
    assert "docker user" in result2

    assert result1["docker user"] == {
        "do not run as root"
    }

    assert result2["docker user"] == {
        "use a non-root user"
    }

    with pytest.raises(FileNotFoundError):
        load_yaml_files("missing.yaml", file2)


# Test 2: Compare KDE names
def test_compare_element_names(tmp_path):
    data1 = {
        "docker user": {"do not run as root"},
        "base image": {"use trusted images"}
    }

    data2 = {
        "docker user": {"do not run as root"},
        "healthcheck": {"define a healthcheck"}
    }

    output = tmp_path / "names.txt"

    differences = compare_element_names(
        data1,
        data2,
        output
    )

    assert set(differences) == {
        "base image",
        "healthcheck"
    }

    assert output.exists()
    assert "base image" in output.read_text()
    assert "healthcheck" in output.read_text()

    # Verify identical inputs
    compare_element_names(data1, data1, output)

    assert output.read_text().strip() == (
        "NO DIFFERENCES IN REGARDS TO ELEMENT NAMES"
    )


# Test 3: Compare security requirements
def test_compare_requirements(tmp_path):
    data1 = {
        "docker user": {
            "do not run as root"
        }
    }

    data2 = {
        "docker user": {
            "do not run as root",
            "use a non-root user"
        }
    }

    output = tmp_path / "requirements.txt"

    differences = compare_requirements(
        data1,
        data2,
        output
    )

    assert differences == [
        ("docker user", "use a non-root user")
    ]

    assert output.exists()

    assert output.read_text().strip() == (
        "docker user,use a non-root user"
    )

    # Verify identical inputs
    compare_requirements(data1, data1, output)

    assert output.read_text().strip() == (
        "NO DIFFERENCES IN REGARDS TO ELEMENT REQUIREMENTS"
    )
