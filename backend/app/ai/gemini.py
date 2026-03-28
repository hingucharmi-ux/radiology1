"""Vertex AI Gemini client for template populate and impression generation."""

import asyncio
import json
import logging
from typing import Any

logger = logging.getLogger(__name__)

# Default model; can override via env
GEMINI_MODEL = "gemini-1.5-flash"

POPULATE_SYSTEM = """You are a radiology assistant. Given a transcript of a dictated radiology report and a template structure, extract the relevant information into JSON format.

Rules:
- Output ONLY valid JSON matching the template field names
- Use empty string "" for fields with no information in the transcript
- Preserve medical terminology from the transcript
- Do not invent data; only extract what is stated
- Field values should be strings unless the template specifies otherwise"""

IMPRESSION_SYSTEM = """You are a radiology specialist. Given radiology findings (from a dictated report), generate a concise clinical impression.

Rules:
- Keep the impression to 1-3 sentences
- Use standard radiology impression format
- Be precise and actionable
- Do not repeat findings verbatim; synthesize into a conclusion
- If no significant findings, state "No acute findings" or similar"""


def _sync_generate(
    project_id: str,
    location: str,
    prompt: str,
    system_instruction: str | None,
    model: str,
) -> str:
    """Synchronous Gemini call (runs in thread)."""
    import vertexai
    from vertexai.generative_models import GenerativeModel, GenerationConfig

    vertexai.init(project=project_id, location=location)
    gen_model = GenerativeModel(
        model,
        system_instruction=[system_instruction] if system_instruction else None,
    )
    config = GenerationConfig(temperature=0.2, max_output_tokens=2048)
    response = gen_model.generate_content(prompt, generation_config=config)
    if not response.candidates:
        raise RuntimeError("Gemini returned no candidates")
    c = response.candidates[0]
    if not c.content or not c.content.parts:
        raise RuntimeError("Gemini returned empty content")
    return (c.content.parts[0].text or "").strip()


async def _call_gemini(
    project_id: str,
    location: str,
    prompt: str,
    system_instruction: str | None = None,
    model: str = GEMINI_MODEL,
) -> str:
    """
    Call Vertex AI Gemini. Returns the raw text response.
    Raises RuntimeError on API failure.
    """
    try:
        return await asyncio.to_thread(
            _sync_generate,
            project_id,
            location,
            prompt,
            system_instruction,
            model,
        )
    except ImportError as e:
        logger.exception("Vertex AI SDK not available: %s", e)
        raise RuntimeError("Vertex AI SDK not installed. pip install google-cloud-aiplatform") from e
    except Exception as e:
        logger.exception("Gemini API error: %s", e)
        raise RuntimeError(f"Gemini API failed: {e}") from e


async def populate_from_transcript(
    project_id: str,
    location: str,
    template_structure: list[dict[str, Any]],
    transcript: str,
) -> dict[str, Any]:
    """
    Use Gemini to extract template field values from a transcript.
    Returns a dict matching the template structure (field name -> value).
    """
    fields_desc = json.dumps(template_structure, indent=2)
    prompt = f"""Template structure (JSON array of field definitions):
{fields_desc}

Transcript:
{transcript}

Extract values for each field. Output ONLY a JSON object with keys matching the field names. Example: {{"finding": "...", "impression": "..."}}"""

    raw = await _call_gemini(
        project_id=project_id,
        location=location,
        prompt=prompt,
        system_instruction=POPULATE_SYSTEM,
    )

    # Parse JSON from response (handle markdown code blocks)
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        logger.warning("Gemini returned invalid JSON: %s", raw[:200])
        raise RuntimeError(f"Failed to parse Gemini response as JSON: {e}") from e


async def generate_impression(
    project_id: str,
    location: str,
    findings: str,
) -> str:
    """
    Use Gemini to generate a radiology impression from findings text.
    Returns a string impression.
    """
    prompt = f"""Findings:
{findings}

Generate a concise clinical impression."""

    return await _call_gemini(
        project_id=project_id,
        location=location,
        prompt=prompt,
        system_instruction=IMPRESSION_SYSTEM,
    )
