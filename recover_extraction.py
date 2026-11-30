
import re
from pathlib import Path
from collections import defaultdict
from difflib import SequenceMatcher

import yaml

from extractor import parse_response


LOG_FILE = Path("outputs/llm_outputs.txt")
OUTPUT_DIR = Path("outputs/recovered")
SIMILARITY_THRESHOLD = 0.80


def normalize(text):
    text = text.casefold()

    text = re.sub(
        r"^(ensure|verify|check)\s+(that\s+)?",
        "",
        text
    )

    text = re.sub(r"\s+", " ", text)

    return text.strip().rstrip(".")


def similarity(first, second):
    return SequenceMatcher(
        None,
        normalize(first),
        normalize(second)
    ).ratio()


def get_titles(chunk):
    titles = []

    for line in chunk.splitlines():
        match = re.match(
            r"^\d+(?:\.\d+)+\s+(.+)$",
            line.strip()
        )

        if match:
            titles.append(match.group(1).strip())

    return titles


def match_requirement(requirement, titles):
    if not titles:
        return None

    scores = [
        (similarity(requirement, title), title)
        for title in titles
    ]

    scores.sort(reverse=True)

    score, title = scores[0]

    if score < SIMILARITY_THRESHOLD:
        return None

    # Reject ambiguous matches
    if len(scores) > 1:
        second_score = scores[1][0]

        if score < 1.0 and score - second_score < 0.05:
            return None

    return title


def recover():
    content = LOG_FILE.read_text(
        encoding="utf-8"
    )

    records = re.split(r"={60}", content)

    documents = defaultdict(
        lambda: defaultdict(set)
    )

    source_titles = defaultdict(set)
    matched_titles = defaultdict(set)

    total = 0
    accepted = 0
    rejected = 0

    for record in records:
        if "*LLM Output*" not in record:
            continue

        # Skip a potentially unfinished log entry
        if not record.strip().endswith("]") and \
           not record.strip().endswith("```"):
            continue

        total += 1

        document = record.split(
            "*Input Document*", 1
        )[1].split(
            "*Prompt Used*", 1
        )[0].strip()

        prompt = record.split(
            "*Prompt Used*", 1
        )[1].split(
            "*Prompt Type*", 1
        )[0]

        response = record.split(
            "*LLM Output*", 1
        )[1].strip()

        chunk = prompt.split(
            "INPUT:", 1
        )[-1].strip()

        titles = get_titles(chunk)

        source_titles[document].update(titles)

        items = parse_response(response)

        for item in items:
            name = item["name"].strip()

            if re.match(
                r"^\d+(?:\.\d+)+",
                name
            ):
                continue

            for requirement in item["requirements"]:

                matched = match_requirement(
                    requirement,
                    titles
                )

                if matched is None:
                    rejected += 1
                    continue

                documents[document][
                    name.casefold()
                ].add(matched)

                matched_titles[document].add(
                    matched
                )

                accepted += 1

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    for document, elements in documents.items():

        nested = {}

        for index, name in enumerate(
            sorted(elements),
            1
        ):
            nested[f"element{index}"] = {
                "name": name,
                "requirements": sorted(
                    elements[name]
                )
            }

        output = OUTPUT_DIR / (
            f"{document}-kdes.yaml"
        )

        with output.open(
            "w",
            encoding="utf-8"
        ) as file:
            yaml.safe_dump(
                nested,
                file,
                sort_keys=False
            )

        print(f"\nDocument: {document}")
        print(f"KDEs recovered: {len(elements)}")

        found = len(matched_titles[document])
        available = len(source_titles[document])

        print(
            f"Unique requirements recovered: "
            f"{found}/{available}"
        )

        print(f"Saved: {output}")

    print("\n" + "=" * 50)
    print("RECOVERY SUMMARY")
    print("=" * 50)

    print(f"Responses processed: {total}")
    print(f"Accepted requirement matches: {accepted}")
    print(f"Rejected requirement matches: {rejected}")


if __name__ == "__main__":
    recover()
