"""Extract key topics from uploaded documents using Hugging Face LLM or offline heuristics."""
import re
from collections import Counter
from typing import Dict, List

from ai_engine.llm_client import UnifiedLLMClient
from ai_engine.prompts import SYSTEM_STATISTICS_EXPERT, TOPIC_EXTRACTION_PROMPT
from ai_engine.response_parser import parse_topics_response

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have",
    "has", "into", "using", "used", "such", "each", "can", "will", "not", "which",
    "their", "than", "also", "more", "other", "page", "data", "system", "between",
}


def extract_topics_from_text(text: str, document_title: str = "") -> Dict:
    client = UnifiedLLMClient()
    excerpt = (text or "")[:6000]
    prompt = TOPIC_EXTRACTION_PROMPT.format(text=excerpt)
    resp = client.generate(prompt, system_prompt=SYSTEM_STATISTICS_EXPERT, temperature=0.2)

    topics = parse_topics_response(resp.text) if resp.text else []
    used_fallback = False

    if not topics:
        topics = _heuristic_topics(excerpt, document_title)
        used_fallback = True

    return {
        "topics": topics,
        "provider": resp.provider,
        "model": resp.model,
        "used_fallback": used_fallback or resp.used_fallback,
        "note": resp.error if (used_fallback or resp.used_fallback) else "",
    }


def _heuristic_topics(text: str, document_title: str) -> List[Dict]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 35]
    words = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", text) if w.lower() not in STOPWORDS]
    top_terms = [w for w, _ in Counter(words).most_common(12)]

    # Look for heading-like short lines
    lines = [ln.strip() for ln in text.splitlines() if 6 <= len(ln.strip()) <= 80 and not ln.strip().startswith("[Page")]
    headings = [ln for ln in lines if ln[0].isupper() and not ln.endswith(".")][:5]

    topics: List[Dict] = []
    if headings:
        for idx, heading in enumerate(headings):
            kw = top_terms[idx * 2 : idx * 2 + 3] or top_terms[:3]
            summary = sentences[idx] if idx < len(sentences) else f"Core concepts covering {heading}."
            topics.append(
                {
                    "title": heading,
                    "summary": summary[:240],
                    "keywords": kw,
                    "page_range": f"{idx + 1}",
                }
            )
    else:
        for idx in range(min(4, max(1, len(top_terms) // 2))):
            kw = top_terms[idx * 2 : idx * 2 + 3]
            title = " & ".join(k.title() for k in kw[:2]) or (document_title or f"Topic {idx + 1}")
            summary = sentences[idx] if idx < len(sentences) else f"Key concepts related to {title}."
            topics.append(
                {
                    "title": title,
                    "summary": summary[:240],
                    "keywords": kw,
                    "page_range": "1",
                }
            )
    return topics
