"""Map document content or topics to competencies in the framework."""
from typing import Optional


def match_competency_for_text(text: str, competencies_qs) -> Optional[object]:
    """Deterministic keyword-overlap matching against active competencies."""
    if not text:
        return competencies_qs.first()
    text_lower = text.lower()
    best_comp = None
    best_score = 0

    for comp in competencies_qs:
        tokens = set((comp.name + " " + comp.description + " " + comp.category.name).lower().split())
        meaningful = {t.strip(".,()[]:;") for t in tokens if len(t) > 3}
        hits = sum(1 for tok in meaningful if tok in text_lower)
        if comp.name.lower() in text_lower:
            hits += 5
        if hits > best_score:
            best_score = hits
            best_comp = comp

    return best_comp or competencies_qs.first()
