"""Validation and deduplication for AI-generated assessment questions."""
import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Set, Tuple


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", (text or "").lower())).strip()


def is_duplicate_question(candidate_text: str, existing_texts: List[str], threshold: float = 0.84) -> bool:
    cand_norm = normalize_text(candidate_text)
    if not cand_norm:
        return True
    for existing in existing_texts:
        ex_norm = normalize_text(existing)
        if cand_norm == ex_norm:
            return True
        if SequenceMatcher(None, cand_norm, ex_norm).ratio() >= threshold:
            return True
    return False


def validate_question_dict(
    item: Dict[str, Any],
    default_type: str = "mcq",
    default_difficulty: str = "medium",
    default_topic: str = "",
) -> Tuple[bool, Dict[str, Any], str]:
    """Validate structure, options, answer key, and metadata of a generated question."""
    if not isinstance(item, dict):
        return False, {}, "Item is not a dictionary"

    q_text = str(item.get("question", "")).strip()
    if len(q_text) < 10:
        return False, {}, "Question text is too short"

    q_type = str(item.get("question_type", default_type)).strip().lower()
    if q_type not in {"mcq", "true_false", "fill_blank"}:
        q_type = default_type

    difficulty = str(item.get("difficulty", default_difficulty)).strip().lower()
    if difficulty not in {"easy", "medium", "hard"}:
        difficulty = default_difficulty

    options = item.get("options") or {}
    correct_answer = str(item.get("correct_answer", "")).strip()

    if q_type == "mcq":
        if not isinstance(options, dict):
            return False, {}, "MCQ options must be a mapping"
        clean_options = {
            str(k).upper().strip(): str(v).strip()
            for k, v in options.items()
            if str(k).upper().strip() in {"A", "B", "C", "D"} and str(v).strip()
        }
        if len(clean_options) < 4:
            return False, {}, "MCQ must contain four non-empty options A-D"
        correct_key = correct_answer.upper().strip()
        if correct_key not in clean_options:
            return False, {}, f"Invalid correct_answer '{correct_answer}' for MCQ"
        options = clean_options
        correct_answer = correct_key

    elif q_type == "true_false":
        options = {"A": "True", "B": "False"}
        upper = correct_answer.upper()
        if upper in {"A", "TRUE", "T"}:
            correct_answer = "A"
        elif upper in {"B", "FALSE", "F"}:
            correct_answer = "B"
        else:
            return False, {}, "Invalid True/False answer"

    else:  # fill_blank
        options = {}
        if not correct_answer:
            return False, {}, "Fill-in-the-blank requires a non-empty correct_answer"

    source_page = item.get("source_page")
    try:
        source_page = int(source_page) if source_page is not None else 1
        if source_page < 1:
            source_page = 1
    except (TypeError, ValueError):
        source_page = 1

    normalized = {
        "question": q_text,
        "question_type": q_type,
        "options": options,
        "correct_answer": correct_answer,
        "explanation": str(item.get("explanation", "")).strip(),
        "difficulty": difficulty,
        "competency": str(item.get("competency", "")).strip(),
        "topic": str(item.get("topic", default_topic)).strip(),
        "source_page": source_page,
    }
    return True, normalized, ""


def validate_and_deduplicate_questions(
    raw_questions: List[Dict[str, Any]],
    existing_texts: List[str],
    default_type: str = "mcq",
    default_difficulty: str = "medium",
    default_topic: str = "",
) -> List[Dict[str, Any]]:
    valid: List[Dict[str, Any]] = []
    seen: List[str] = list(existing_texts)
    for item in raw_questions:
        ok, clean, _ = validate_question_dict(
            item,
            default_type=default_type,
            default_difficulty=default_difficulty,
            default_topic=default_topic,
        )
        if not ok:
            continue
        if is_duplicate_question(clean["question"], seen):
            continue
        seen.append(clean["question"])
        valid.append(clean)
    return valid
