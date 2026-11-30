
import re
from pathlib import Path

from extractor import (
    parse_response,
    validate_extracted_items
)

log_file = Path("outputs/llm_outputs.txt")

content = log_file.read_text(encoding="utf-8")

records = re.split(r"={60}", content)

total = 0
parsed_count = 0
validated_count = 0
rejected_count = 0
invalid_json = 0

for record in records:
    if "*LLM Output*" not in record:
        continue

    total += 1

    prompt = record.split("*Prompt Used*", 1)[1]
    prompt = prompt.split("*Prompt Type*", 1)[0]

    response = record.split("*LLM Output*", 1)[1].strip()

    chunk = prompt.split("INPUT:", 1)[-1].strip()

    parsed = parse_response(response)

    if not parsed:
        invalid_json += 1
        continue

    parsed_count += 1

    validated = validate_extracted_items(
        parsed,
        chunk
    )

    if validated:
        validated_count += 1
    else:
        rejected_count += 1

print("=" * 50)
print("EXTRACTION QUALITY REPORT")
print("=" * 50)

print(f"Total LLM responses: {total}")
print(f"Successfully parsed: {parsed_count}")
print(f"Failed parsing: {invalid_json}")
print(f"Passed validation: {validated_count}")
print(f"Rejected by validation: {rejected_count}")

if total:
    print(
        f"Parsing success rate: "
        f"{parsed_count / total * 100:.2f}%"
    )

    print(
        f"Validation success rate: "
        f"{validated_count / total * 100:.2f}%"
    )
