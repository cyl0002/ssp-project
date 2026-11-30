
import argparse
from pathlib import Path

import yaml


NO_NAME_DIFF = "NO DIFFERENCES IN REGARDS TO ELEMENT NAMES"

NO_REQ_DIFF = "NO DIFFERENCES IN REGARDS TO ELEMENT REQUIREMENTS"


# Function 1: Load and validate the two YAML files
def load_yaml_files(file1, file2):
    documents = []

    for filename in (file1, file2):
        path = Path(filename)

        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        if path.suffix.lower() not in (".yaml", ".yml"):
            raise ValueError("Input must be a YAML file.")

        with path.open("r", encoding="utf-8") as file:
            data = yaml.safe_load(file)

        if not isinstance(data, dict):
            raise ValueError(f"Invalid YAML structure: {path}")

        elements = {}

        for item in data.values():
            if not isinstance(item, dict):
                raise ValueError("Invalid element structure.")

            name = item.get("name")
            requirements = item.get("requirements")

            if not isinstance(name, str) or not name.strip():
                raise ValueError("Invalid element name.")

            if not isinstance(requirements, list):
                raise ValueError("Invalid requirements list.")

            if not all(
                isinstance(req, str) for req in requirements
            ):
                raise ValueError("Requirements must be strings.")

            name = name.strip().casefold()

            normalized_requirements = {
                " ".join(req.split()).rstrip(".").casefold()
                for req in requirements
                if req.strip()
            }

            if name not in elements:
                elements[name] = set()

            elements[name].update(normalized_requirements)

        documents.append(elements)

    return documents[0], documents[1]


# Function 2: Compare names of key data elements
def compare_element_names(
    data1,
    data2,
    output_file="outputs/element_names_diff.txt"
):
    names1 = set(data1.keys())
    names2 = set(data2.keys())

    removed = names1 - names2
    added = names2 - names1

    differences = sorted(removed | added)

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not differences:
        content = NO_NAME_DIFF
    else:
        content = "\n".join(differences)

    output_path.write_text(
        content + "\n",
        encoding="utf-8"
    )

    print(f"Element name differences: {len(differences)}")
    print(f"Saved: {output_path}")

    return differences


# Function 3: Compare security requirements
def compare_requirements(
    data1,
    data2,
    output_file="outputs/element_requirements_diff.txt"
):
    all_names = set(data1.keys()) | set(data2.keys())

    differences = []

    for name in sorted(all_names):
        requirements1 = data1.get(name, set())
        requirements2 = data2.get(name, set())

        changed = requirements1.symmetric_difference(
            requirements2
        )

        for requirement in sorted(changed):
            differences.append((name, requirement))

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not differences:
        content = NO_REQ_DIFF
    else:
        content = "\n".join(
            f"{name},{requirement}"
            for name, requirement in differences
        )

    output_path.write_text(
        content + "\n",
        encoding="utf-8"
    )

    print(f"Requirement differences: {len(differences)}")
    print(f"Saved: {output_path}")

    return differences


# Run the comparator independently
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Compare Docker CIS YAML files."
    )

    parser.add_argument("yaml1")
    parser.add_argument("yaml2")
    parser.add_argument("--output", default="outputs")

    args = parser.parse_args()

    data1, data2 = load_yaml_files(
        args.yaml1,
        args.yaml2
    )

    output_dir = Path(args.output)

    compare_element_names(
        data1,
        data2,
        output_dir / "element_names_diff.txt"
    )

    compare_requirements(
        data1,
        data2,
        output_dir / "element_requirements_diff.txt"
    )

    print("\nComparison complete.")
