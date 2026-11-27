"""Document extraction, chunking, embedding, and semantic retrieval (FAISS / TF-IDF)."""
import logging
import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from django.conf import settings
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)


def clean_extracted_text(text: str) -> str:
    """Remove excessive whitespace and noisy artifacts while keeping paragraph structure."""
    if not text:
        return ""
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    cleaned = "\n".join(ln for ln in lines if ln)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def extract_pages_from_file(file_path: str, file_type: str) -> Tuple[List[Dict], str]:
    """Extract page-indexed text from PDF, DOCX, or TXT files (with optional OCR)."""
    ext = file_type.lower().lstrip(".")
    pages: List[Dict] = []

    if ext == "pdf":
        import fitz  # PyMuPDF

        doc = fitz.open(file_path)
        for idx, page in enumerate(doc, start=1):
            text = clean_extracted_text(page.get_text("text"))
            if not text:
                text = _try_ocr_pdf_page(page)
            if text:
                pages.append({"page_number": idx, "text": text})
        doc.close()

    elif ext == "docx":
        from docx import Document as DocxDocument

        doc = DocxDocument(file_path)
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        # Group ~12 paragraphs per logical page
        page_size = 12
        for i in range(0, max(1, len(paragraphs)), page_size):
            chunk = clean_extracted_text("\n".join(paragraphs[i : i + page_size]))
            if chunk:
                pages.append({"page_number": (i // page_size) + 1, "text": chunk})

    elif ext == "txt":
        raw = Path(file_path).read_text(encoding="utf-8", errors="ignore")
        cleaned = clean_extracted_text(raw)
        if cleaned:
            words = cleaned.split()
            page_words = 450
            for i in range(0, len(words), page_words):
                pages.append(
                    {
                        "page_number": (i // page_words) + 1,
                        "text": " ".join(words[i : i + page_words]),
                    }
                )
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

    full_text = "\n\n".join(f"[Page {p['page_number']}]\n{p['text']}" for p in pages)
    return pages, full_text


def _try_ocr_pdf_page(page) -> str:
    """Optional OCR fallback when Tesseract is installed on the host."""
    try:
        import pytesseract
        from PIL import Image
        import io

        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        return clean_extracted_text(pytesseract.image_to_string(img))
    except Exception:
        return ""


def chunk_pages(pages: List[Dict], target_words: int = 420, overlap_words: int = 60) -> List[Dict]:
    """Split extracted pages into ~500-800 token chunks with overlap and page provenance."""
    chunks: List[Dict] = []
    chunk_index = 0

    for page in pages:
        page_num = page["page_number"]
        words = page["text"].split()
        if not words:
            continue
        start = 0
        while start < len(words):
            end = min(len(words), start + target_words)
            content = " ".join(words[start:end]).strip()
            if content:
                chunks.append(
                    {
                        "chunk_index": chunk_index,
                        "page_number": page_num,
                        "content": content,
                        "token_count": int(len(content.split()) * 1.3),
                    }
                )
                chunk_index += 1
            if end >= len(words):
                break
            start = max(0, end - overlap_words)

    return chunks


def _try_sentence_transformer_embeddings(texts: List[str]) -> Tuple[bool, List[List[float]]]:
    provider = getattr(settings, "EMBEDDING_PROVIDER", "auto")
    if provider == "tfidf":
        return False, []
    try:
        from sentence_transformers import SentenceTransformer

        model_name = getattr(settings, "EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        model = SentenceTransformer(model_name)
        vectors = model.encode(texts, normalize_embeddings=True)
        return True, [vec.tolist() for vec in vectors]
    except Exception as exc:
        logger.info("SentenceTransformers unavailable (%s); using TF-IDF retrieval.", exc)
        return False, []


def embed_and_index_chunks(document_id: int, chunks: List[Dict]) -> List[Dict]:
    """Compute embeddings (SentenceTransformers + FAISS if available, else TF-IDF metadata)."""
    if not chunks:
        return chunks

    texts = [c["content"] for c in chunks]
    ok, vectors = _try_sentence_transformer_embeddings(texts)
    if ok and vectors:
        for chunk, vec in zip(chunks, vectors):
            chunk["embedding_json"] = vec
        _save_faiss_index(document_id, vectors)
    else:
        for chunk in chunks:
            chunk["embedding_json"] = []
    return chunks


def _save_faiss_index(document_id: int, vectors: List[List[float]]) -> None:
    try:
        import faiss

        arr = np.array(vectors, dtype="float32")
        index = faiss.IndexFlatIP(arr.shape[1])
        index.add(arr)
        index_dir = Path(settings.VECTOR_STORE_DIR) / "faiss_index"
        index_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(index, str(index_dir / f"doc_{document_id}.index"))
    except Exception as exc:
        logger.debug("FAISS index skipped: %s", exc)


def retrieve_relevant_chunks(document, query: str = "", top_k: int = 5) -> List[Dict]:
    """Retrieve the most relevant chunks for a topic/query using FAISS or TF-IDF cosine similarity."""
    chunk_qs = list(document.chunks.order_by("chunk_index").values("chunk_index", "page_number", "content", "embedding_json"))
    if not chunk_qs:
        return []

    if not query.strip() or len(chunk_qs) <= top_k:
        return chunk_qs[:top_k]

    # Try FAISS + SentenceTransformers if vectors exist
    if chunk_qs[0].get("embedding_json"):
        ok, q_vecs = _try_sentence_transformer_embeddings([query])
        if ok and q_vecs:
            try:
                import faiss

                index_path = Path(settings.VECTOR_STORE_DIR) / "faiss_index" / f"doc_{document.id}.index"
                if index_path.exists():
                    index = faiss.read_index(str(index_path))
                    q_arr = np.array(q_vecs, dtype="float32")
                    _, indices = index.search(q_arr, min(top_k, len(chunk_qs)))
                    return [chunk_qs[i] for i in indices[0] if 0 <= i < len(chunk_qs)]
            except Exception:
                pass

    # Reliable TF-IDF cosine similarity fallback (always works offline)
    corpus = [c["content"] for c in chunk_qs]
    try:
        vectorizer = TfidfVectorizer(stop_words="english")
        matrix = vectorizer.fit_transform(corpus + [query])
        sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()
        ranked_indices = np.argsort(-sims)[:top_k]
        return [chunk_qs[int(i)] for i in ranked_indices]
    except Exception:
        return chunk_qs[:top_k]
