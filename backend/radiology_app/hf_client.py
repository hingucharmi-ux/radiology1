import json
import os
import re
from typing import Dict, List, Tuple

import requests
from dotenv import load_dotenv

load_dotenv()

HF_TOKEN = os.getenv("HF_TOKEN")
if not HF_TOKEN:
    raise RuntimeError("HF_TOKEN missing in .env file")

KEYWORD_MODEL_ID = os.getenv("RADIOLOGY_KEYWORD_MODEL", "meta-llama/Llama-3.1-8B-Instruct")


def _build_model_candidates(model_id: str) -> List[str]:
    # Keep only the explicit model id to avoid invalid fallback variants.
    return [model_id]


MODEL_CANDIDATES = _build_model_candidates(KEYWORD_MODEL_ID)

SYSTEM_RULES = (
    "You are a radiology NLP assistant.\n"
    "Extract only radiology keywords.\n"
    "Do not add explanations.\n"
    "Return valid JSON only.\n"
    "Only include terms explicitly present in the input text.\n"
    "Use exactly these top-level keys: anatomy, findings, measurements, classification.\n"
    "Each key must map to an array of strings.\n"
    "If no keywords exist for a key, return an empty array."
)

SCHEMA_KEYS = ("anatomy", "findings", "measurements", "classification")

CHUNK_SIZE = int(os.getenv("RADIOLOGY_TEXT_CHUNK_SIZE", "5000"))
CHUNK_OVERLAP = int(os.getenv("RADIOLOGY_TEXT_CHUNK_OVERLAP", "500"))


class HFInferenceError(RuntimeError):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _normalize_keyword(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" \t\n\r,.;:\"'`()[]{}")


def _dedupe_keep_order(values: List[str]) -> List[str]:
    seen = set()
    output: List[str] = []
    for item in values:
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        output.append(item)
    return output


def _empty_schema() -> Dict[str, List[str]]:
    return {key: [] for key in SCHEMA_KEYS}


def _parse_json_struct_from_text(raw_text: str) -> Dict[str, List[str]]:
    text = raw_text.strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            out = _empty_schema()
            for key in SCHEMA_KEYS:
                value = parsed.get(key, [])
                if isinstance(value, list):
                    out[key] = [str(x) for x in value]
            return out
    except Exception:
        pass

    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                out = _empty_schema()
                for key in SCHEMA_KEYS:
                    value = parsed.get(key, [])
                    if isinstance(value, list):
                        out[key] = [str(x) for x in value]
                return out
        except Exception:
            pass

    return _empty_schema()


def _build_prompt(text: str) -> str:
    return f"{SYSTEM_RULES}\n\nRadiology report:\n{text}\n\nOutput:"


def _extract_error_text(response: requests.Response) -> str:
    body = response.text
    try:
        body_json = response.json()
        if isinstance(body_json, dict) and "error" in body_json:
            body = str(body_json["error"])
    except Exception:
        pass
    return body


def _call_generation_model(text: str) -> Dict[str, List[str]]:
    max_new_tokens = 4096
    prompt = _build_prompt(text)

    errors: List[str] = []
    data = None

    for model_id in MODEL_CANDIDATES:
        common_headers = {
            "Authorization": f"Bearer {HF_TOKEN}",
            "Content-Type": "application/json",
        }

        chat_url = "https://router.huggingface.co/v1/chat/completions"
        chat_payload = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": SYSTEM_RULES},
                {"role": "user", "content": f"Radiology report:\n{text}\n\nOutput:"},
            ],
            "temperature": 0.0,
            "max_tokens": max_new_tokens,
        }
        response = requests.post(chat_url, headers=common_headers, json=chat_payload, timeout=180)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, dict):
                choices = data.get("choices", [])
                if choices and isinstance(choices[0], dict):
                    message = choices[0].get("message", {})
                    generated_text = str(message.get("content", ""))
                    return _parse_json_struct_from_text(generated_text)
            # If shape is unexpected, fall through to inference endpoint.

        else:
            body = _extract_error_text(response)
            error_msg = f"{response.status_code} via {chat_url} (model={model_id}): {body}"
            errors.append(error_msg)
            if response.status_code in {401, 403}:
                raise HFInferenceError(f"{KEYWORD_MODEL_ID}: {error_msg}", status_code=response.status_code)

        infer_url = f"https://router.huggingface.co/hf-inference/models/{model_id}"
        infer_payload = {
            "inputs": prompt,
            "parameters": {
                "max_new_tokens": max_new_tokens,
                "temperature": 0.0,
                "top_p": 0.95,
                "return_full_text": False,
            },
            "options": {"wait_for_model": True},
        }
        response = requests.post(infer_url, headers=common_headers, json=infer_payload, timeout=180)
        if response.status_code == 200:
            data = response.json()
            break

        body = _extract_error_text(response)
        error_msg = f"{response.status_code} via {infer_url}: {body}"
        errors.append(error_msg)

        if response.status_code in {401, 403}:
            raise HFInferenceError(f"{KEYWORD_MODEL_ID}: {error_msg}", status_code=response.status_code)

    if data is None:
        last = errors[-1] if errors else "unknown error"
        if "404 via" in last:
            status_code = 404
        elif "503 via" in last:
            status_code = 503
        else:
            status_code = 502
        raise HFInferenceError(f"{KEYWORD_MODEL_ID}: {last}", status_code=status_code)

    generated_text = ""
    if isinstance(data, list) and data and isinstance(data[0], dict):
        generated_text = str(data[0].get("generated_text", ""))
    elif isinstance(data, dict):
        generated_text = str(data.get("generated_text", ""))

    return _parse_json_struct_from_text(generated_text)


def _normalize_and_filter_for_text(values: List[str], text: str) -> List[str]:
    text_l = text.lower()
    cleaned = [_normalize_keyword(v.lower()) for v in values]
    cleaned = [v for v in cleaned if len(v) > 1]
    cleaned = [v for v in cleaned if v in text_l]
    return _dedupe_keep_order(cleaned)


def _merge_structs(parts: List[Dict[str, List[str]]], text: str) -> Dict[str, List[str]]:
    merged = _empty_schema()
    for part in parts:
        for key in SCHEMA_KEYS:
            merged[key].extend(part.get(key, []))
    for key in SCHEMA_KEYS:
        merged[key] = _normalize_and_filter_for_text(merged[key], text)
    return merged


def _split_text_for_model(text: str) -> List[str]:
    normalized = re.sub(r"\r\n?", "\n", text.strip())
    if len(normalized) <= CHUNK_SIZE:
        return [normalized]
    chunks: List[str] = []
    start = 0
    step = max(CHUNK_SIZE - CHUNK_OVERLAP, 500)
    while start < len(normalized):
        end = min(start + CHUNK_SIZE, len(normalized))
        chunk = normalized[start:end]
        if end < len(normalized):
            # Prefer splitting on a boundary for cleaner prompts.
            boundary = max(chunk.rfind("\n"), chunk.rfind(". "))
            if boundary > 1000:
                end = start + boundary + 1
                chunk = normalized[start:end]
        chunks.append(chunk.strip())
        start = end if end > start else start + step
    return [c for c in chunks if c]


def extract_radiology_keywords_with_source(text: str) -> Tuple[Dict[str, List[str]], str]:
    if not text or not text.strip():
        return _empty_schema(), "none"
    chunks = _split_text_for_model(text)
    all_parts: List[Dict[str, List[str]]] = []
    for chunk in chunks:
        all_parts.append(_call_generation_model(chunk))
    return _merge_structs(all_parts, text), KEYWORD_MODEL_ID


def extract_radiology_keywords(text: str) -> Dict[str, List[str]]:
    keywords, _ = extract_radiology_keywords_with_source(text)
    return keywords


def generate_text_with_source(
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 3072,
    temperature: float = 0.1,
) -> Tuple[str, str]:
    errors: List[str] = []
    headers = {
        "Authorization": f"Bearer {HF_TOKEN}",
        "Content-Type": "application/json",
    }
    chat_url = "https://router.huggingface.co/v1/chat/completions"

    for model_id in MODEL_CANDIDATES:
        payload = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        response = requests.post(chat_url, headers=headers, json=payload, timeout=180)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, dict):
                choices = data.get("choices", [])
                if choices and isinstance(choices[0], dict):
                    message = choices[0].get("message", {})
                    content = str(message.get("content", "")).strip()
                    if content:
                        return content, model_id
            errors.append(f"200 via {chat_url} (model={model_id}): empty completion content")
            continue

        body = _extract_error_text(response)
        error_msg = f"{response.status_code} via {chat_url} (model={model_id}): {body}"
        errors.append(error_msg)
        if response.status_code in {401, 403}:
            raise HFInferenceError(f"{KEYWORD_MODEL_ID}: {error_msg}", status_code=response.status_code)

    last = errors[-1] if errors else "unknown error"
    if "404 via" in last:
        status_code = 404
    elif "503 via" in last:
        status_code = 503
    else:
        status_code = 502
    raise HFInferenceError(f"{KEYWORD_MODEL_ID}: {last}", status_code=status_code)
