
# Continuous Security Requirements Analysis


## Team Information

- Name: Chrystal Lee
- Banner ID: 904300391
- Auburn Email: cyl0002

- Name: Sahana Donti
- Banner ID: 
- Auburn Email: szd0137

## Large Language Model

- Model: Google Gemma 3 1B IT
- Model ID: `google/gemma-3-1b-it`
- Model Source: https://huggingface.co/google/gemma-3-1b-it

## Project Overview

This project automates the extraction, comparison, and analysis of Docker CIS security requirements. It uses a large language model to extract key data elements (KDEs) and security requirements from two versions of Docker CIS benchmark documents.

The differences between the documents are mapped to Hadolint rules, which are used to analyze Dockerfiles and generate a CSV report.

## Task 1: Extractor

The extractor uses Google Gemma 3 1B IT to identify key data elements and their associated security requirements from PDF documents.

Three prompting techniques are implemented:

- Zero-shot prompting
- Few-shot prompting
- Chain-of-thought prompting

The PDF documents are divided into smaller batches of numbered CIS requirements. The model responses are parsed and validated against the original requirement titles.

The extracted data is saved in YAML format. All prompts and model responses are recorded in a text file for traceability.

## Task 2: Comparator

The comparator reads two YAML files and identifies differences in key data element names and their associated security requirements.

The comparator supports both different and identical input documents. Results are saved in two separate text files.

## Task 3: Executor

The executor maps differences in security requirements to relevant Hadolint rules.

If no differences or mappings are found, all Hadolint rules are used.

Dockerfiles are processed in batches to improve performance. When specific rules are mapped, the reported findings are filtered to those rules.

The resulting CSV file contains the following columns:

- FilePath
- DefaultSeverity
- RULEID
- COUNT

## Task 4: Repository and Automation

The project includes 13 unit tests, a GitHub Actions workflow, local Git hooks, dependency documentation, and support for PyInstaller packaging.

## Technologies Used

- Python 3.14
- Google Gemma 3 1B IT
- PyTorch
- Hugging Face Transformers
- PyPDF
- PyYAML
- Pandas
- Hadolint
- Docker
- Pytest
- PyInstaller
- GitHub Actions

## Project Structure

    ssp-project/
    |-- .github/
    |   |-- workflows/
    |       |-- tests.yml
    |-- .githooks/
    |   |-- post-merge
    |   |-- post-rewrite
    |-- inputs/
    |-- dockerfiles/
    |-- outputs/
    |-- tests/
    |   |-- test_extractor.py
    |   |-- test_comparator.py
    |   |-- test_executor.py
    |-- extractor.py
    |-- comparator.py
    |-- executor.py
    |-- main.py
    |-- check_extraction.py
    |-- recover_extraction.py
    |-- PROMPT.md
    |-- README.md
    |-- requirements.txt
    |-- .gitignore

## Installation

This project was developed using Visual Studio Code and Ubuntu through Windows Subsystem for Linux (WSL).

### Virtual Environment

    python3 -m venv .venv
    source .venv/bin/activate

### Dependencies

    python -m pip install --upgrade pip
    pip install torch --index-url https://download.pytorch.org/whl/cpu
    pip install -r requirements.txt

### Hugging Face Authentication

The Gemma model requires an authorized Hugging Face account.

Request access at:

https://huggingface.co/google/gemma-3-1b-it

After accepting the model license agreement, authenticate using:

    hf auth login

Access tokens should not be committed to the repository.

### Hadolint Installation

Hadolint can be installed as a native Linux executable or accessed through Docker.

Native installation:

    mkdir -p ~/.local/bin
    curl -fL https://github.com/hadolint/hadolint/releases/download/v2.15.0/hadolint-linux-x86_64 -o ~/.local/bin/hadolint
    chmod +x ~/.local/bin/hadolint
    export PATH="$HOME/.local/bin:$PATH"

Docker alternative:

    docker pull hadolint/hadolint

Verify the native installation:

    hadolint --version

### Input Documents and Dataset

Place the Docker CIS benchmark PDFs in the inputs directory.

The Dockerfile dataset is provided separately through the course project instructions. Extract the dataset into the dockerfiles directory.

The dataset is not included in this repository because of its size.

## Running the Project

### Full Execution

    python main.py inputs/docker-cis-v0.pdf inputs/docker-cis-v1.pdf dockerfiles

This command executes the extractor, comparator, and executor.

### Small Demonstration

    python main.py inputs/docker-cis-v0.pdf inputs/docker-cis-v1.pdf dockerfiles --max-chunks 1 --limit 100 --output outputs/demo

This command processes one chunk from each PDF and analyzes 100 Dockerfiles for demonstration purposes.

### Reuse Existing Extraction Results

    python main.py inputs/docker-cis-v0.pdf inputs/docker-cis-v1.pdf dockerfiles --reuse-extraction --output outputs

This option avoids repeating LLM inference when the required YAML files already exist.

### Run the Extractor Independently

    python extractor.py inputs/docker-cis-v0.pdf inputs/docker-cis-v1.pdf --output outputs

### Run the Comparator Independently

    python comparator.py outputs/docker-cis-v0-kdes.yaml outputs/docker-cis-v1-kdes.yaml

### Run the Executor Independently

    python executor.py outputs/element_names_diff.txt outputs/element_requirements_diff.txt dockerfiles

### Identical Document Comparison

    python main.py inputs/docker-cis-v1.pdf inputs/docker-cis-v1.pdf dockerfiles --limit 100

The expected comparison result is no differences in element names or requirements.

## Output Files

The application generates the following files:

- docker-cis-v0-kdes.yaml
- docker-cis-v1-kdes.yaml
- llm_outputs.txt
- element_names_diff.txt
- element_requirements_diff.txt
- hadolint_rules.txt
- hadolint_results.csv

The YAML filenames depend on the input documents.

## Testing

Run all unit tests:

    python -m pytest tests/ -v

Run individual test suites:

    python -m pytest tests/test_extractor.py -v
    python -m pytest tests/test_comparator.py -v
    python -m pytest tests/test_executor.py -v

The project contains:

- 6 extractor tests
- 3 comparator tests
- 4 executor tests

All 13 unit tests passed during local development.

Mock LLM responses and Hadolint results are used in selected unit tests to allow automated testing without requiring model downloads or the complete Dockerfile dataset.

Actual Gemma inference and Hadolint execution were also tested separately.

## Continuous Integration

GitHub Actions is configured to execute all unit tests on pushes, pull requests, and manual workflow runs.

Local Git hooks can be enabled with:

    git config core.hooksPath .githooks

These hooks execute the unit tests after supported merge and rebase operations.

## Executable Build

The project can be packaged using PyInstaller:

    pyinstaller --noconfirm --onedir --name ssp-project --collect-all transformers --collect-all torch main.py

The expected executable location is:

    dist/ssp-project/ssp-project

Example execution:

    ./dist/ssp-project/ssp-project inputs/docker-cis-v0.pdf inputs/docker-cis-v1.pdf dockerfiles

The executable requires access to the input documents, Dockerfile dataset, Gemma model, and Hadolint.

## Preliminary Results

The application was tested using the course-provided Dockerfile dataset.

A 100-file demonstration produced 471 Hadolint violations.

A 1,000-file benchmark produced 4,829 violations and completed in approximately 23.12 seconds using native Hadolint.

These results were obtained using preliminary extraction outputs and are not the results of the complete dataset analysis.

## LLM Output Evaluation

The check_extraction.py script evaluates saved model responses and reports parsing and validation success rates.

    python check_extraction.py

The recover_extraction.py script attempts to recover paraphrased security requirements by comparing them with the original CIS requirement titles using fuzzy string matching.

    python recover_extraction.py

Recovered outputs are saved separately to preserve the original extraction results.

## Full Extraction Results

The extractor processed 117 detected CIS security requirements
from each input document using 30 chunks per document and three
prompting techniques.

A total of 180 LLM responses were recorded.

- Successfully parsed responses: 117 (65.00%)
- Responses passing strict validation: 59 (32.78%)
- Responses rejected after parsing: 58
- Responses failing parsing or structure checks: 63
- Element name differences: 22
- Element requirement differences: 32

Supplementary fuzzy-matching recovery identified 84 unique
requirements for version 0 and 66 for version 1.

The recovery process is supplementary and does not guarantee
correct associations between KDEs and requirements.

The extractor also supports checkpoint recovery, allowing
previously recorded model responses to be reused after an
interruption.

## Full Hadolint Analysis Results

The complete Dockerfile dataset was analyzed using Hadolint version 2.15.0. Since no applicable rule mappings were identified from the security requirement differences, all available Hadolint rules were used.

| Metric | Result |
|---|---:|
| Dockerfiles attempted | 795,134 |
| Successfully analyzed | 795,132 |
| Failed Dockerfiles | 2 |
| Total violations | 2,261,830 |
| Successful analysis rate | 99.9997% |

During the initial dataset analysis, Hadolint encountered an internal error associated with rule DL3000. To address this issue, fault-tolerant batch processing was implemented to isolate problematic Dockerfiles and continue analyzing the remaining files.

SQLite-based checkpoint recovery was also implemented to preserve completed batches and allow interrupted scans to resume without repeating completed work.

The final results are stored in `hadolint_results.csv`, and failed Dockerfiles are documented in `hadolint_errors.txt`.


## Final Release and Deliverables

The packaged executable and complete analysis results are available at:

https://github.com/cyl0002/ssp-project/releases/tag/v1.0.0

### Running the Prebuilt Executable

Download `ssp-project-linux-x86_64.tar.gz` from the GitHub release.

Extract the archive:

    tar -xzf ssp-project-linux-x86_64.tar.gz

Run the executable:

    ./ssp-project/ssp-project inputs/docker-cis-v0.pdf inputs/docker-cis-v1.pdf dockerfiles

The executable requires a compatible Linux or WSL environment,
Hadolint, and Hugging Face access to the Gemma model.

### Final Analysis Results

Download `ssp-project-results.tar.gz` from the GitHub release.

The archive includes:

- Two KDE YAML files
- Complete LLM response log
- Element name differences
- Element requirement differences
- Hadolint rule mapping report
- Full Hadolint CSV results
- Hadolint error log

The large CSV file is distributed through GitHub Releases
rather than directly in the source repository.

### Resuming Large Dataset Analysis

The supplemental checkpoint scanner can be executed using:

    python scan_with_checkpoints.py

Completed batches are stored in a SQLite database.
If interrupted, rerun the same command to resume analysis.

## Limitations

- Gemma may generate inconsistent KDE names or incorrectly associate requirements with resources.
- Some model responses may not contain valid JSON.
- Strict validation may reject valid paraphrased requirements.
- Fuzzy matching improves coverage but does not guarantee semantic correctness.
- Hadolint rule mapping is based on keyword and regular expression matching.
- The comparator does not perform semantic equivalence analysis.
- Full extraction and dataset analysis require significant processing time.
- Interrupted extraction does not currently resume automatically.

## References

- Course project instructions:
  https://github.com/paser-group/continuous-secsoft/tree/master/ssp-fall26/project

- Google Gemma:
  https://huggingface.co/google/gemma-3-1b-it

- Hadolint:
  https://github.com/hadolint/hadolint

- PyInstaller:
  https://pyinstaller.org/

- Pytest:
  https://docs.pytest.org/
