
import multiprocessing
import argparse
import shutil
from pathlib import Path

from extractor import extract_kdes

from comparator import (
    load_yaml_files,
    compare_element_names,
    compare_requirements
)

from executor import (
    load_difference_files,
    map_hadolint_rules,
    execute_hadolint,
    generate_csv
)


def main():
    parser = argparse.ArgumentParser(
        description="Continuous Security Requirements Analysis"
    )

    parser.add_argument(
        "pdf1",
        help="First CIS benchmark PDF"
    )

    parser.add_argument(
        "pdf2",
        help="Second CIS benchmark PDF"
    )

    parser.add_argument(
        "dataset",
        help="Dockerfile dataset directory"
    )

    parser.add_argument(
        "--output",
        default="outputs"
    )

    parser.add_argument(
        "--max-chunks",
        type=int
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

    parser.add_argument(
        "--reuse-extraction",
        action="store_true",
        help="Reuse existing YAML outputs"
    )

    args = parser.parse_args()

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    pdf1 = Path(args.pdf1)
    pdf2 = Path(args.pdf2)

    yaml1 = output / f"{pdf1.stem}-kdes.yaml"
    yaml2 = output / f"{pdf2.stem}-kdes.yaml"

    # Task 1
    print("\n" + "=" * 50)
    print("TASK 1: EXTRACTOR")
    print("=" * 50)

    if args.reuse_extraction:
        if not yaml1.exists() or not yaml2.exists():
            raise FileNotFoundError(
                "Existing YAML outputs were not found."
            )

        print("Reusing existing YAML files.")

    else:
        (output / "llm_outputs.txt").write_text(
            "",
            encoding="utf-8"
        )

        extract_kdes(
            pdf1,
            pdf2,
            output_dir=output,
            max_chunks=args.max_chunks
        )

    # Task 2
    print("\n" + "=" * 50)
    print("TASK 2: COMPARATOR")
    print("=" * 50)

    data1, data2 = load_yaml_files(
        yaml1,
        yaml2
    )

    names_file = output / "element_names_diff.txt"

    requirements_file = (
        output / "element_requirements_diff.txt"
    )

    compare_element_names(
        data1,
        data2,
        names_file
    )

    compare_requirements(
        data1,
        data2,
        requirements_file
    )

    # Task 3
    print("\n" + "=" * 50)
    print("TASK 3: EXECUTOR")
    print("=" * 50)

    names, requirements = load_difference_files(
        names_file,
        requirements_file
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

    print("\n" + "=" * 50)
    print("PROJECT EXECUTION COMPLETE")
    print("=" * 50)

    print(f"Results saved in: {output.resolve()}")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
