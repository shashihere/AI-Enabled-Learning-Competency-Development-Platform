"""AI Question & MCQ Generator powered by Hugging Face free LLM + RAG + validation."""
import json
import re
from difflib import SequenceMatcher
from typing import Any, Dict, List

from ai_engine.document_rag import retrieve_relevant_chunks
from ai_engine.llm_client import UnifiedLLMClient

SYSTEM_PROMPT = (
    "You are an expert in India's Official Statistical System and capacity building. "
    "Always return strictly valid JSON."
)

QUIZ_GENERATION_PROMPT = """Generate exactly {num_questions} assessment questions ONLY from the supplied learning material.
- Question Type: {question_type} (mcq, true_false, fill_blank)
- Difficulty: {difficulty} (easy, medium, hard)
- Topic: {topic} | Competency: {competency_name}
- For `mcq`, provide 4 options ("A", "B", "C", "D") and `correct_answer` in "A".."D".
- For `true_false`, options {{"A": "True", "B": "False"}} and `correct_answer` "A" or "B".
- For `fill_blank`, include `______` in `question`, `options: {{}}`, and exact short `correct_answer`.

Return ONLY valid JSON:
{{"questions": [{{"question": "...", "question_type": "{question_type}", "options": {{"A": "...", "B": "...", "C": "...", "D": "..."}}, "correct_answer": "A", "explanation": "...", "difficulty": "{difficulty}", "competency": "{competency_name}", "topic": "{topic}", "source_page": 1}}]}}

Learning Material:
{context}
"""


def _parse_questions_json(raw_text: str) -> List[Dict[str, Any]]:
    if not raw_text:
        return []
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    for candidate in (cleaned, (re.search(r"(\{[\s\S]*\})", cleaned) or [None, ""])[1]):
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list):
                return parsed["questions"]
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass
    return []


def _validate_and_dedup(
    raw_questions: List[Dict[str, Any]],
    existing_texts: List[str],
    default_type: str,
    default_difficulty: str,
    default_topic: str,
) -> List[Dict[str, Any]]:
    def norm(t: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", (t or "").lower())).strip()

    valid, seen = [], [norm(x) for x in existing_texts if x]
    for item in raw_questions:
        if not isinstance(item, dict):
            continue
        q_text = str(item.get("question", "")).strip()
        if len(q_text) < 10:
            continue
        q_norm = norm(q_text)
        if any(q_norm == s or SequenceMatcher(None, q_norm, s).ratio() >= 0.84 for s in seen):
            continue

        q_type = str(item.get("question_type", default_type)).lower()
        if q_type not in {"mcq", "true_false", "fill_blank"}:
            q_type = default_type
        difficulty = str(item.get("difficulty", default_difficulty)).lower()
        if difficulty not in {"easy", "medium", "hard"}:
            difficulty = default_difficulty

        options = item.get("options") or {}
        ans = str(item.get("correct_answer", "")).strip()
        if q_type == "mcq":
            if not isinstance(options, dict):
                continue
            options = {str(k).upper(): str(v).strip() for k, v in options.items() if str(k).upper() in {"A", "B", "C", "D"} and str(v).strip()}
            ans = ans.upper()
            if len(options) < 4 or ans not in options:
                continue
        elif q_type == "true_false":
            options = {"A": "True", "B": "False"}
            ans = "A" if ans.upper() in {"A", "TRUE", "T"} else ("B" if ans.upper() in {"B", "FALSE", "F"} else "")
            if not ans:
                continue
        else:
            options = {}
            if not ans:
                continue

        try:
            page = max(1, int(item.get("source_page") or 1))
        except (TypeError, ValueError):
            page = 1

        seen.append(q_norm)
        valid.append({
            "question": q_text,
            "question_type": q_type,
            "options": options,
            "correct_answer": ans,
            "explanation": str(item.get("explanation", "")).strip(),
            "difficulty": difficulty,
            "competency": str(item.get("competency", "")).strip(),
            "topic": str(item.get("topic", default_topic)).strip(),
            "source_page": page,
        })
    return valid


def generate_questions_from_document(
    document,
    num_questions: int = 5,
    difficulty: str = "medium",
    question_type: str = "mcq",
    topic: str = "",
    competency_name: str = "Official Statistics",
    include_explanation: bool = True,
    include_source: bool = True,
    existing_questions: List[str] = None,
) -> Dict[str, Any]:
    existing_questions = existing_questions or []
    chunks = retrieve_relevant_chunks(document, query=f"{topic} {competency_name}".strip(), top_k=6)
    if not chunks:
        return {"questions": [], "provider": "none", "model": "none", "used_fallback": True, "message": "No extracted chunks."}

    context = "\n\n---\n\n".join(f"[Source Page {c['page_number']}]\n{c['content']}" for c in chunks)[:8000]
    prompt = QUIZ_GENERATION_PROMPT.format(
        num_questions=num_questions,
        question_type=question_type,
        difficulty=difficulty,
        topic=topic or document.title,
        competency_name=competency_name,
        context=context,
    )

    resp = UnifiedLLMClient().generate(prompt, system_prompt=SYSTEM_PROMPT, temperature=0.3, max_tokens=2200)
    validated = _validate_and_dedup(
        _parse_questions_json(resp.text),
        existing_texts=existing_questions,
        default_type=question_type,
        default_difficulty=difficulty,
        default_topic=topic or document.title,
    )

    used_fallback = resp.used_fallback or len(validated) == 0
    if len(validated) < num_questions:
        validated.extend(
            _grounded_fallback_questions(
                chunks=chunks,
                count=num_questions - len(validated),
                question_type=question_type,
                difficulty=difficulty,
                topic=topic or document.title,
                competency_name=competency_name,
                existing_texts=existing_questions + [q["question"] for q in validated],
            )
        )

    validated = validated[:num_questions]
    for q in validated:
        if not include_explanation:
            q["explanation"] = ""
        if not include_source:
            q["source_page"] = None

    return {
        "questions": validated,
        "provider": resp.provider,
        "model": resp.model,
        "used_fallback": used_fallback,
        "message": resp.error if used_fallback else "Generated via Hugging Face LLM.",
    }


def _grounded_fallback_questions(
    chunks: List[Dict],
    count: int,
    question_type: str,
    difficulty: str,
    topic: str,
    competency_name: str,
    existing_texts: List[str],
) -> List[Dict[str, Any]]:
    sentences, all_terms, seen, results = [], [], set(existing_texts), []
    skip = {"which", "where", "there", "these", "those", "their", "about", "using", "based", "within"}
    for c in chunks:
        for sent in re.split(r"(?<=[.!?])\s+", c["content"]):
            s = re.sub(r"\s+", " ", sent).strip()
            if 45 <= len(s) <= 220 and not s.startswith("[Page"):
                sentences.append((s, c.get("page_number", 1)))
                for term in re.findall(r"\b[A-Za-z][A-Za-z\-]{4,}\b", s):
                    if term.lower() not in skip and term not in all_terms:
                        all_terms.append(term)

    for idx, (sent, page) in enumerate(sentences):
        if len(results) >= count:
            break
        words = [w for w in re.findall(r"\b[A-Za-z][A-Za-z\-]{4,}\b", sent) if w.lower() not in skip]
        if not words:
            continue
        target = max(words, key=len)

        if question_type == "true_false":
            q_text = f"According to the training material on {topic}: {sent}"
            opts, ans = {"A": "True", "B": "False"}, "A"
        elif question_type == "fill_blank":
            blanked = re.sub(rf"\b{re.escape(target)}\b", "______", sent, count=1)
            if "______" not in blanked:
                continue
            q_text, opts, ans = f"Complete the statement: {blanked}", {}, target
        else:
            blanked = re.sub(rf"\b{re.escape(target)}\b", "______", sent, count=1)
            if "______" not in blanked:
                continue
            q_text = f"Based on the material, which term completes: \"{blanked}\"?"
            distractors = [t for t in all_terms if t.lower() != target.lower()][:3]
            while len(distractors) < 3:
                distractors.append(f"Option-{len(distractors) + 1}")
            pool = [target] + distractors
            shift = idx % 4
            rotated = pool[shift:] + pool[:shift]
            keys = ["A", "B", "C", "D"]
            opts, ans = dict(zip(keys, rotated)), keys[rotated.index(target)]

        if q_text in seen:
            continue
        seen.add(q_text)
        results.append({
            "question": q_text,
            "question_type": question_type,
            "options": opts,
            "correct_answer": ans,
            "explanation": f"From page {page}: \"{sent}\"",
            "difficulty": difficulty,
            "competency": competency_name,
            "topic": topic,
            "source_page": page,
        })
    return results
