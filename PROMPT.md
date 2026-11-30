# LLM Prompts

Model: google/gemma-3-1b-it

## zero-shot

Extract key data elements and their security requirements from the Docker CIS text.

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

Return a JSON array of objects containing 'name' and 'requirements' fields.
Requirements must be a list of strings.

INPUT:
[Extracted CIS requirement text]

## few-shot

Extract key data elements and their security requirements from the Docker CIS text.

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

Example input:
1.1.6 Ensure auditing is configured for /etc/docker
3.1 Ensure /etc/docker is owned by root

Example output:
[{"name": "/etc/docker", "requirements": ["Ensure auditing is configured for /etc/docker", "Ensure /etc/docker is owned by root"]}]

Return only a JSON array using this structure.
Do not include the example in your actual results.

INPUT:
[Extracted CIS requirement text]

## chain-of-thought

Extract key data elements and security requirements using the following steps:
1. Identify each numbered requirement title.
2. Identify the resource associated with the title.
3. Choose a concise, consistent resource name.
4. Group original requirement titles by resource.
5. Verify the results and return valid JSON.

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

Return only the final JSON array containing 'name' and 'requirements' fields.

INPUT:
[Extracted CIS requirement text]

