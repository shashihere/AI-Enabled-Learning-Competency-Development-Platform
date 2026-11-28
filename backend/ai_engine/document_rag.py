"""Document extraction (PDF, DOCX, TXT), chunking, TF-IDF retrieval, topic extraction & competency mapping."""
import json
import re
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ai_engine.llm_client import UnifiedLLMClient

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have",
    "has", "into", "using", "used", "such", "each", "can", "will", "not", "which",
    "their", "than", "also", "more", "other", "page", "data", "system", "between",
}

TOPIC_EXTRACTION_PROMPT = """Analyze the following official statistics training document excerpt and extract 4 to 8 key learning topics.
Return ONLY valid JSON:
{{"topics": [{{"title": "Topic title", "summary": "1-2 sentence summary", "keywords": ["k1", "k2"], "page_range": "1-3"}}]}}

Document Text:
{text}
"""


def clean_extracted_text(text: str) -> str:
    if not text:
        return ""
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(ln for ln in lines if ln)).strip()


def extract_pages_from_file(file_path: str, file_type: str) -> Tuple[List[Dict], str]:
    ext = file_type.lower().lstrip(".")
    pages: List[Dict] = []

    if ext == "pdf":
        import fitz

        doc = fitz.open(file_path)
        for idx, page in enumerate(doc, start=1):
            text = clean_extracted_text(page.get_text("text"))
            if text:
                pages.append({"page_number": idx, "text": text})
        doc.close()
    elif ext == "docx":
        from docx import Document as DocxDocument

        doc = DocxDocument(file_path)
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for i in range(0, max(1, len(paragraphs)), 12):
            chunk = clean_extracted_text("\n".join(paragraphs[i : i + 12]))
            if chunk:
                pages.append({"page_number": (i // 12) + 1, "text": chunk})
    elif ext == "txt":
        cleaned = clean_extracted_text(Path(file_path).read_text(encoding="utf-8", errors="ignore"))
        words = cleaned.split()
        for i in range(0, len(words), 450):
            pages.append({"page_number": (i // 450) + 1, "text": " ".join(words[i : i + 450])})
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

    full_text = "\n\n".join(f"[Page {p['page_number']}]\n{p['text']}" for p in pages)
    return pages, full_text


def chunk_pages(pages: List[Dict], target_words: int = 420, overlap_words: int = 60) -> List[Dict]:
    chunks: List[Dict] = []
    chunk_index = 0
    for page in pages:
        words = page["text"].split()
        start = 0
        while start < len(words):
            end = min(len(words), start + target_words)
            content = " ".join(words[start:end]).strip()
            if content:
                chunks.append(
                    {
                        "chunk_index": chunk_index,
                        "page_number": page["page_number"],
                        "content": content,
                        "token_count": int(len(content.split()) * 1.3),
                    }
                )
                chunk_index += 1
            if end >= len(words):
                break
            start = max(0, end - overlap_words)
    return chunks


def retrieve_relevant_chunks(document, query: str = "", top_k: int = 5) -> List[Dict]:
    chunk_qs = list(document.chunks.order_by("chunk_index").values("chunk_index", "page_number", "content"))
    if not chunk_qs or not query.strip() or len(chunk_qs) <= top_k:
        return chunk_qs[:top_k]

    try:
        vectorizer = TfidfVectorizer(stop_words="english")
        matrix = vectorizer.fit_transform([c["content"] for c in chunk_qs] + [query])
        sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()
        return [chunk_qs[int(i)] for i in np.argsort(-sims)[:top_k]]
    except Exception:
        return chunk_qs[:top_k]


def extract_topics_from_text(text: str, document_title: str = "") -> Dict:
    excerpt = (text or "")[:6000]
    resp = UnifiedLLMClient().generate(
        TOPIC_EXTRACTION_PROMPT.format(text=excerpt),
        system_prompt="You are an expert in India's Official Statistical System. Return valid JSON only.",
        temperature=0.2,
    )
    topics = []
    if resp.text:
        cleaned = re.sub(r"^```(?:json)?|```$", "", resp.text.strip(), flags=re.IGNORECASE | re.MULTILINE).strip()
        try:
            data = json.loads(cleaned)
            if isinstance(data, dict) and isinstance(data.get("topics"), list):
                topics = data["topics"]
        except Exception:
            pass

    used_fallback = len(topics) == 0
    if used_fallback:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", excerpt) if len(s.strip()) > 35]
        words = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", excerpt) if w.lower() not in STOPWORDS]
        top_terms = [w for w, _ in Counter(words).most_common(10)]
        for idx in range(min(4, max(1, len(top_terms) // 2))):
            kw = top_terms[idx * 2 : idx * 2 + 3]
            title = " & ".join(k.title() for k in kw[:2]) or (document_title or f"Topic {idx + 1}")
            summary = sentences[idx] if idx < len(sentences) else f"Key concepts related to {title}."
            topics.append({"title": title, "summary": summary[:240], "keywords": kw, "page_range": "1"})

    return {
        "topics": topics,
        "provider": resp.provider,
        "model": resp.model,
        "used_fallback": used_fallback or resp.used_fallback,
        "note": resp.error if (used_fallback or resp.used_fallback) else "",
    }


def match_competency_for_text(text: str, competencies_qs) -> Optional[object]:
    if not text:
        return competencies_qs.first()
    text_lower = text.lower()
    best_comp, best_score = None, 0
    for comp in competencies_qs:
        tokens = set((comp.name + " " + comp.description + " " + comp.category.name).lower().split())
        hits = sum(1 for tok in tokens if len(tok) > 3 and tok.strip(".,()[]:;") in text_lower)
        if comp.name.lower() in text_lower:
            hits += 5
        if hits > best_score:
            best_score, best_comp = hits, comp
    return best_comp or competencies_qs.first()
