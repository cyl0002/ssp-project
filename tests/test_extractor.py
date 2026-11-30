
from pathlib import Path

import pytest
import yaml

from extractor import (
    validate_inputs,
    zero_shot_prompt,
    few_shot_prompt,
    chain_of_thought_prompt,
    extract_kdes,
    save_llm_outputs
)

PDF1 = Path("inputs/docker-cis-v0.pdf")
PDF2 = Path("inputs/docker-cis-v1.pdf")


# Test 1: Input validation
def test_validate_inputs():
    documents = validate_inputs(PDF1, PDF2)

    assert len(documents) == 2
    assert all(len(text) > 0 for text in documents)

    with pytest.raises(FileNotFoundError):
        validate_inputs("missing.pdf", PDF2)


# Test 2: Zero-shot prompt
def test_zero_shot_prompt():
    text = "Ensure Docker auditing is configured."
    prompt = zero_shot_prompt(text)

    assert isinstance(prompt, str)
    assert text in prompt
    assert "requirements" in prompt


# Test 3: Few-shot prompt
def test_few_shot_prompt():
    text = "Ensure Docker auditing is configured."
    prompt = few_shot_prompt(text)

    assert isinstance(prompt, str)
    assert text in prompt
    assert "Example input" in prompt
    assert "Example output" in prompt


# Test 4: Chain-of-thought prompt
def test_chain_of_thought_prompt():
    text = "Ensure Docker auditing is configured."
    prompt = chain_of_thought_prompt(text)

    assert isinstance(prompt, str)
    assert text in prompt
    assert "1." in prompt
    assert "5." in prompt



# Test 5: KDE extraction and YAML generation
def test_extract_kdes(tmp_path):
    calls = []

    def mock_generator(prompt):
        calls.append(prompt)

        return (
            '[{"name": "Docker daemon", '
            '"requirements": '
            '["Ensure auditing is configured for the Docker daemon"]}]'
        )

    results, logs = extract_kdes(
        PDF1,
        PDF2,
        output_dir=tmp_path,
        max_chunks=1,
        generator=mock_generator
    )

    assert len(results) == 2
    assert len(calls) == 6
    assert len(logs) == 6

    for pdf in (PDF1, PDF2):
        output = tmp_path / f"{pdf.stem}-kdes.yaml"

        assert output.exists()

        with output.open() as file:
            data = yaml.safe_load(file)

        assert "element1" in data
        assert "name" in data["element1"]
        assert "requirements" in data["element1"]


# Test 6: LLM output logging
def test_save_llm_outputs(tmp_path):
    records = [
        {
            "model": "google/gemma-3-1b-it",
            "document": "test-document",
            "prompt": "Extract requirements",
            "type": "zero-shot",
            "output": "Test response"
        }
    ]

    output = tmp_path / "llm_outputs.txt"

    save_llm_outputs(records, output)

    assert output.exists()

    content = output.read_text()

    assert "*LLM Name*" in content
    assert "*Prompt Used*" in content
    assert "*Prompt Type*" in content
    assert "*LLM Output*" in content
    assert "Test response" in content
