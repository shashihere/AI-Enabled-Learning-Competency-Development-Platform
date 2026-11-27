"""Prompt templates for Hugging Face LLM tasks."""

SYSTEM_STATISTICS_EXPERT = (
    "You are an expert in India's Official Statistical System, statistical methodology, "
    "data quality, survey design, and public-sector capacity building. Always return strictly valid JSON."
)

QUIZ_GENERATION_PROMPT = """Generate exactly {num_questions} assessment questions ONLY from the supplied learning material.

Configuration:
- Question Type: {question_type} (allowed: mcq, true_false, fill_blank)
- Difficulty: {difficulty} (easy, medium, hard)
- Target Topic: {topic}
- Competency: {competency_name}
- Include Explanation: {include_explanation}
- Include Source Reference: {include_source}

Rules:
1. Ground every question strictly in the supplied learning material. Do NOT invent unsupported facts.
2. For `mcq`: provide exactly 4 options ("A", "B", "C", "D") and set `correct_answer` to one of "A", "B", "C", "D".
3. For `true_false`: provide options {{"A": "True", "B": "False"}} and set `correct_answer` to "A" or "B".
4. For `fill_blank`: include `______` in `question`, set `options` to {{}}, and set `correct_answer` to the exact short word/phrase.
5. Set `source_page` to the integer page number from the chunk metadata.

Return ONLY valid JSON matching this schema:
{{
  "questions": [
    {{
      "question": "Question text here?",
      "question_type": "{question_type}",
      "options": {{"A": "...", "B": "...", "C": "...", "D": "..."}},
      "correct_answer": "A",
      "explanation": "Clear explanation citing the material.",
      "difficulty": "{difficulty}",
      "competency": "{competency_name}",
      "topic": "{topic}",
      "source_page": 1
    }}
  ]
}}

Supplied Learning Material:
{context}
"""

TOPIC_EXTRACTION_PROMPT = """Analyze the following official statistics training document excerpt and extract 4 to 8 key learning topics.

Return ONLY valid JSON in this format:
{{
  "topics": [
    {{
      "title": "Topic title",
      "summary": "1-2 sentence summary",
      "keywords": ["keyword1", "keyword2", "keyword3"],
      "page_range": "1-3"
    }}
  ]
}}

Document Text:
{text}
"""
