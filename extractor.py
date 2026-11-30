
import argparse
import re
import json
import logging
from pathlib import Path
from functools import lru_cache

import yaml
from pypdf import PdfReader

MODEL_NAME = "google/gemma-3-1b-it"
EXTRACTION_RULES = """
Follow these extraction rules:
- A key data element is a Docker resource, file, directory,
  setting, component, or configuration.
- Never use a numbered CIS requirement ID as an element name.
- Use short, consistent names for equivalent Docker resources.
- Preserve exact file paths and configuration names.
- Do not invent resources or requirements.
- Use the original requirement title as the requirement text.
- Do not include descriptions, rationale, or assessment types
  as separate requirements.
- Group requirements that refer to the same resource.
- Do not create duplicate elements.
- Return only valid JSON.
"""

logging.getLogger("pypdf").setLevel(logging.ERROR)


# Function 1: Validate the two input documents
def validate_inputs(pdf1, pdf2):
    documents = []

    for filename in (pdf1, pdf2):
        path = Path(filename)

        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        if path.suffix.lower() != ".pdf":
            raise ValueError("Input must be a PDF file.")

        with path.open("rb") as file:
            if file.read(5) != b"%PDF-":
                raise ValueError(f"Invalid PDF: {path}")

        reader = PdfReader(path)

        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")

        text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

        if not text.strip():
            raise ValueError(f"No readable text in {path}")

        documents.append(text)

    return documents


# Function 2: Zero-shot prompt
def zero_shot_prompt(text):
    return (
        "Extract key data elements and their security "
        "requirements from the Docker CIS text.\n"
        + EXTRACTION_RULES
        + "\nReturn a JSON array of objects containing "
        "'name' and 'requirements' fields.\n"
        "Requirements must be a list of strings.\n\n"
        f"INPUT:\n{text}"
    )


# Function 3: Few-shot prompt
def few_shot_prompt(text):
    return (
        "Extract key data elements and their security "
        "requirements from the Docker CIS text.\n"
        + EXTRACTION_RULES
        + "\nExample input:\n"
        "1.1.6 Ensure auditing is configured for /etc/docker\n"
        "3.1 Ensure /etc/docker is owned by root\n\n"
        "Example output:\n"
        '[{"name": "/etc/docker", "requirements": '
        '["Ensure auditing is configured for /etc/docker", '
        '"Ensure /etc/docker is owned by root"]}]\n\n'
        "Return only a JSON array using this structure.\n"
        "Do not include the example in your actual results.\n\n"
        f"INPUT:\n{text}"
    )


# Function 4: Chain-of-thought prompt
def chain_of_thought_prompt(text):
    return (
        "Extract key data elements and security requirements "
        "using the following steps:\n"
        "1. Identify each numbered requirement title.\n"
        "2. Identify the resource associated with the title.\n"
        "3. Choose a concise, consistent resource name.\n"
        "4. Group original requirement titles by resource.\n"
        "5. Verify the results and return valid JSON.\n"
        + EXTRACTION_RULES
        + "\nReturn only the final JSON array containing "
        "'name' and 'requirements' fields.\n\n"
        f"INPUT:\n{text}"
    )


# Helper: Extract numbered CIS requirement sections
def split_requirements(text):
    text = re.sub(
        r"(?m)^\s*Page\s+\d+\s*$",
        "",
        text
    )

    pattern = re.compile(
        r"(?m)^[ \t]*(\d+(?:\.\d+)+)[ \t]+"
        r"([^\n]+(?:\n[^\n]+){0,3}?)"
        r"\s*\((Automated|Manual)\)[ \t]*$"
    )

    matches = list(pattern.finditer(text))
    sections = {}

    for index, match in enumerate(matches):
        start = match.end()

        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(text)
        )

        body = text[start:end]

        # Skip table of contents entries
        if not re.search(
            r"Profile Applicability\s*:",
            body
        ):
            continue

        title = " ".join(match.group(2).split())

        description_match = re.search(
            r"Description\s*:\s*(.*?)"
            r"(?=Rationale\s*:|Impact\s*:|Audit\s*:|"
            r"Remediation\s*:|$)",
            body,
            re.DOTALL
        )

        description = ""

        if description_match:
            description = " ".join(
                description_match.group(1).split()
            )

        section = (
            f"{match.group(1)} {title}\n"
            f"Assessment: {match.group(3)}\n"
            f"Description: {description[:1500]}"
        )

        sections[match.group(1)] = section

    if not sections:
        raise ValueError(
            "No numbered CIS requirements were found."
        )

    return list(sections.values())


# Helper: Combine requirements into smaller batches
def create_chunks(sections, batch_size=4):
    return [
        "\n\n".join(sections[i:i + batch_size])
        for i in range(0, len(sections), batch_size)
    ]


# Helper: Load the model only once

@lru_cache(maxsize=1)
def load_model():
    import torch
    from transformers import pipeline

    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)

    return pipeline(
        "text-generation",
        model=MODEL_NAME,
        device=-1,
        dtype=torch.float32
    )


# Helper: Run Gemma
def generate_response(prompt):
    model = load_model()

    messages = [
        {
            "role": "user",
            "content": prompt
        }
    ]

    output = model(
        messages,
        max_new_tokens=512,
        max_time=180,
        do_sample=False
    )

    return output[0]["generated_text"][-1]["content"]



def parse_response(response):
    decoder = json.JSONDecoder()

    for index, character in enumerate(response):
        if character != "[":
            continue

        try:
            data, _ = decoder.raw_decode(response[index:])
        except json.JSONDecodeError:
            continue

        if not isinstance(data, list):
            continue

        results = []

        for item in data:
            if not isinstance(item, dict):
                continue

            name = item.get("name")
            requirements = item.get("requirements")

            if not isinstance(name, str):
                continue

            # Reject requirement IDs used as element names
            if re.fullmatch(r"\d+(?:\.\d+)*", name.strip()):
                continue

            if not isinstance(requirements, list):
                continue

            requirements = [
                req.strip()
                for req in requirements
                if isinstance(req, str) and req.strip()
            ]

            if name.strip() and requirements:
                results.append({
                    "name": name.strip(),
                    "requirements": requirements
                })

        if results:
            return results

    return []


def validate_extracted_items(items, chunk):
    titles = {}

    for line in chunk.splitlines():
        match = re.match(
            r"^\d+(?:\.\d+)+\s+(.+)$",
            line.strip()
        )

        if match:
            title = match.group(1).strip()
            key = title.casefold().rstrip(".")
            titles[key] = title

    validated = []

    for item in items:
        name = item["name"].strip()

        # Reject names beginning with requirement IDs
        if re.match(r"^\d+(?:\.\d+)+", name):
            continue

        requirements = set()

        for requirement in item["requirements"]:
            key = requirement.strip().casefold().rstrip(".")

            # Only accept requirements present in the source
            if key in titles:
                requirements.add(titles[key])

        if requirements:
            validated.append({
                "name": name,
                "requirements": sorted(requirements)
            })

    return validated


def load_checkpoints(log_file):
    path = Path(log_file)

    if not path.exists():
        return {}

    content = path.read_text(encoding="utf-8")

    checkpoints = {}

    # Only process completed log entries
    records = re.split(r"={60}", content)[:-1]

    for record in records:
        try:
            document = record.split(
                "*Input Document*", 1
            )[1].split(
                "*Prompt Used*", 1
            )[0].strip()

            prompt = record.split(
                "*Prompt Used*", 1
            )[1].split(
                "*Prompt Type*", 1
            )[0].strip()

            prompt_type = record.split(
                "*Prompt Type*", 1
            )[1].split(
                "*LLM Output*", 1
            )[0].strip()

            response = record.split(
                "*LLM Output*", 1
            )[1].strip()

            key = (
                document,
                prompt_type,
                prompt
            )

            checkpoints[key] = response

        except IndexError:
            continue

    return checkpoints

# Function 5: Extract KDEs and generate YAML
def extract_kdes(
    pdf1,
    pdf2,
    output_dir="outputs",
    max_chunks=None,
    generator=None
):
    documents = validate_inputs(pdf1, pdf2)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    generator = generator or generate_response

    techniques = {
        "zero-shot": zero_shot_prompt,
        "few-shot": few_shot_prompt,
        "chain-of-thought": chain_of_thought_prompt
    }

    results = {}
    logs = []

    checkpoints = load_checkpoints(
        output_dir / "llm_outputs.txt"
    )

    print(
        f"Loaded {len(checkpoints)} saved responses.",
        flush=True
    )

    for filename, text in zip(
        (pdf1, pdf2),
        documents
    ):
        stem = Path(filename).stem

        if stem in results:
            continue

        sections = split_requirements(text)
        chunks = create_chunks(sections)

        if max_chunks is not None:
            chunks = chunks[:max_chunks]

        elements = {}

        print(
            f"\nProcessing {stem}: "
            f"{len(sections)} requirements, "
            f"{len(chunks)} chunks",
            flush=True
        )


        for index, chunk in enumerate(chunks, 1):
            for prompt_type, prompt_function in techniques.items():

                print(
                    f"Chunk {index}/{len(chunks)}: "
                    f"{prompt_type}",
                    flush=True
                )

                prompt = prompt_function(chunk)

                checkpoint_key = (
                    stem,
                    prompt_type,
                    prompt.strip()
                )

                cached = checkpoint_key in checkpoints

                if cached:
                    response = checkpoints[checkpoint_key]

                    print(
                        "Reusing saved response.",
                        flush=True
                    )

                else:
                    response = generator(prompt)

                record = {
                    "model": MODEL_NAME,
                    "document": stem,
                    "prompt": prompt,
                    "type": prompt_type,
                    "output": response
                }

                logs.append(record)

                if not cached:
                    save_llm_outputs(
                        [record],
                        output_dir / "llm_outputs.txt",
                        append=True
                    )

                    checkpoints[checkpoint_key] = response

                parsed = parse_response(response)
                parsed = validate_extracted_items(parsed, chunk)

                if not parsed:
                    print(
                        "Warning: Could not parse response.",
                        flush=True
                    )

                for item in parsed:
                    name = item["name"]
                    key = name.casefold()

                    if key not in elements:
                        elements[key] = {
                            "name": name,
                            "requirements": set()
                        }

                    elements[key]["requirements"].update(
                        item["requirements"]
                    )

        nested = {}

        for index, element in enumerate(
            sorted(
                elements.values(),
                key=lambda item: item["name"].casefold()
            ),
            1
        ):
            nested[f"element{index}"] = {
                "name": element["name"],
                "requirements": sorted(
                    element["requirements"]
                )
            }

        if not nested:
            raise RuntimeError(
                f"No KDEs extracted from {stem}"
            )

        yaml_path = output_dir / f"{stem}-kdes.yaml"

        with yaml_path.open(
            "w",
            encoding="utf-8"
        ) as file:
            yaml.safe_dump(
                nested,
                file,
                sort_keys=False,
                allow_unicode=True
            )

        results[stem] = nested

        print(f"Saved: {yaml_path}", flush=True)

    return results, logs


# Function 6: Save the prompts and LLM responses
def save_llm_outputs(records, filename, append=False):
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)

    mode = "a" if append else "w"

    with path.open(mode, encoding="utf-8") as file:
        for record in records:
            file.write(
                f"*LLM Name*\n{record['model']}\n\n"
                f"*Input Document*\n{record['document']}\n\n"
                f"*Prompt Used*\n{record['prompt']}\n\n"
                f"*Prompt Type*\n{record['type']}\n\n"
                f"*LLM Output*\n{record['output']}\n\n"
                f"{'=' * 60}\n\n"
            )

    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Extract Docker CIS security requirements."
    )

    parser.add_argument("pdf1")
    parser.add_argument("pdf2")
    parser.add_argument("--output", default="outputs")
    parser.add_argument("--max-chunks", type=int)

    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.mkdir(parents=True, exist_ok=True)

    extract_kdes(
        args.pdf1,
        args.pdf2,
        args.output,
        args.max_chunks
    )

    print("\nExtraction complete.")
