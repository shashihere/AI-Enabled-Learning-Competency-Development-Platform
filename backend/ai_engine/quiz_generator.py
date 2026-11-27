"""AI Question & MCQ Generator powered by Hugging Face free LLMs + RAG."""
import re
from typing import Any, Dict, List

from ai_engine.document_rag import retrieve_relevant_chunks
from ai_engine.llm_client import UnifiedLLMClient
from ai_engine.prompts import QUIZ_GENERATION_PROMPT, SYSTEM_STATISTICS_EXPERT
from ai_engine.question_validator import validate_and_deduplicate_questions
from ai_engine.response_parser import parse_questions_response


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
    query = " ".join(part for part in [topic, competency_name] if part).strip()
    chunks = retrieve_relevant_chunks(document, query=query, top_k=6)
    if not chunks:
        return {
            "questions": [],
            "provider": "none",
            "model": "none",
            "used_fallback": True,
            "message": "Document has no extracted text chunks.",
        }

    context_blocks = [
        f"[Source Page {c['page_number']}]\n{c['content']}"
        for c in chunks
    ]
    context_text = "\n\n---\n\n".join(context_blocks)[:8000]

    prompt = QUIZ_GENERATION_PROMPT.format(
        num_questions=num_questions,
        question_type=question_type,
        difficulty=difficulty,
        topic=topic or document.title,
        competency_name=competency_name,
        include_explanation="Yes" if include_explanation else "No",
        include_source="Yes" if include_source else "No",
        context=context_text,
    )

    client = UnifiedLLMClient()
    resp = client.generate(prompt, system_prompt=SYSTEM_STATISTICS_EXPERT, temperature=0.3, max_tokens=2400)
    raw_questions = parse_questions_response(resp.text) if resp.text else []
    validated = validate_and_deduplicate_questions(
        raw_questions,
        existing_texts=existing_questions,
        default_type=question_type,
        default_difficulty=difficulty,
        default_topic=topic or document.title,
    )

    used_fallback = resp.used_fallback or len(validated) == 0
    if len(validated) < num_questions:
        fallback_needed = num_questions - len(validated)
        fallback_qs = _grounded_fallback_questions(
            chunks=chunks,
            count=fallback_needed,
            question_type=question_type,
            difficulty=difficulty,
            topic=topic or document.title,
            competency_name=competency_name,
            include_explanation=include_explanation,
            existing_texts=existing_questions + [q["question"] for q in validated],
        )
        validated.extend(fallback_qs)

    validated = validated[:num_questions]
    if not include_explanation:
        for q in validated:
            q["explanation"] = ""
    if not include_source:
        for q in validated:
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
    include_explanation: bool,
    existing_texts: List[str],
) -> List[Dict[str, Any]]:
    """Deterministic document-grounded question generator when HF_TOKEN is absent or offline."""
    candidates: List[Dict[str, Any]] = []
    seen = set(existing_texts)

    # Collect informative sentences with key concepts
    sentence_records: List[Dict[str, Any]] = []
    for chunk in chunks:
        page = chunk.get("page_number", 1)
        for sent in re.split(r"(?<=[.!?])\s+", chunk["content"]):
            sent_clean = re.sub(r"\s+", " ", sent).strip()
            if 45 <= len(sent_clean) <= 220 and not sent_clean.startswith("[Page"):
                sentence_records.append({"sentence": sent_clean, "page": page})

    # Extract domain terms across chunks for distractors
    all_terms = []
    for rec in sentence_records:
        for term in re.findall(r"\b[A-Za-z][A-Za-z\-]{4,}\b", rec["sentence"]):
            if term.lower() not in {"which", "where", "there", "these", "those", "their", "about", "using", "based"}:
                if term not in all_terms:
                    all_terms.append(term)

    for idx, rec in enumerate(sentence_records):
        if len(candidates) >= count:
            break
        sent = rec["sentence"]
        page = rec["page"]
        keywords = [
            w for w in re.findall(r"\b[A-Za-z][A-Za-z\-]{4,}\b", sent)
            if w.lower() not in {"which", "where", "there", "these", "those", "their", "about", "using", "based", "within"}
        ]
        if not keywords:
            continue
        target_term = max(keywords, key=len)

        if question_type == "true_false":
            q_text = f"According to the training material on {topic}: {sent}"
            if q_text in seen:
                continue
            seen.add(q_text)
            candidates.append(
                {
                    "question": q_text,
                    "question_type": "true_false",
                    "options": {"A": "True", "B": "False"},
                    "correct_answer": "A",
                    "explanation": f"Directly supported on page {page}: \"{sent}\"" if include_explanation else "",
                    "difficulty": difficulty,
                    "competency": competency_name,
                    "topic": topic,
                    "source_page": page,
                }
            )
        elif question_type == "fill_blank":
            blanked = re.sub(rf"\b{re.escape(target_term)}\b", "______", sent, count=1)
            q_text = f"Complete the statement from the document: {blanked}"
            if q_text in seen or "______" not in q_text:
                continue
            seen.add(q_text)
            candidates.append(
                {
                    "question": q_text,
                    "question_type": "fill_blank",
                    "options": {},
                    "correct_answer": target_term,
                    "explanation": f"Source sentence (page {page}): \"{sent}\"" if include_explanation else "",
                    "difficulty": difficulty,
                    "competency": competency_name,
                    "topic": topic,
                    "source_page": page,
                }
            )
        else:
            blanked = re.sub(rf"\b{re.escape(target_term)}\b", "______", sent, count=1)
            if "______" not in blanked:
                continue
            q_text = f"Based on the learning material, which term best completes the statement: \"{blanked}\"?"
            if q_text in seen:
                continue
            seen.add(q_text)
            distractors = [t for t in all_terms if t.lower() != target_term.lower()][:3]
            while len(distractors) < 3:
                distractors.append(f"Concept-{len(distractors) + 1}")
            opts_list = [target_term] + distractors[:3]
            shift = idx % 4
            rotated = opts_list[shift:] + opts_list[:shift]
            keys = ["A", "B", "C", "D"]
            options = dict(zip(keys, rotated))
            correct_key = keys[rotated.index(target_term)]
            candidates.append(
                {
                    "question": q_text,
                    "question_type": "mcq",
                    "options": options,
                    "correct_answer": correct_key,
                    "explanation": f"From page {page} of the document: \"{sent}\"" if include_explanation else "",
                    "difficulty": difficulty,
                    "competency": competency_name,
                    "topic": topic,
                    "source_page": page,
                }
            )

    return candidates[:count]
