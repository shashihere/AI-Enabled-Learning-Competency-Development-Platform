"""JSON parsing and cleaning utilities for LLM responses."""
import json
import re
from typing import Any, Dict, List


def extract_json_payload(raw_text: str) -> Dict[str, Any]:
    """Extract JSON object from raw LLM response (handles markdown code fences)."""
    if not raw_text:
        return {}

    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        if isinstance(parsed, list):
            return {"questions": parsed}
    except json.JSONDecodeError:
        pass

    brace_match = re.search(r"(\{[\s\S]*\})", cleaned)
    if brace_match:
        try:
            parsed = json.loads(brace_match.group(1))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    return {}


def parse_questions_response(raw_text: str) -> List[Dict[str, Any]]:
    payload = extract_json_payload(raw_text)
    questions = payload.get("questions", [])
    return questions if isinstance(questions, list) else []


def parse_topics_response(raw_text: str) -> List[Dict[str, Any]]:
    payload = extract_json_payload(raw_text)
    topics = payload.get("topics", [])
    return topics if isinstance(topics, list) else []
