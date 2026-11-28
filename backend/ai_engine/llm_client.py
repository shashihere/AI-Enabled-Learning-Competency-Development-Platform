"""Hugging Face Free LLM client (Inference API + Router)."""
import logging
import os
from dataclasses import dataclass
from typing import List

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    used_fallback: bool = False
    error: str = ""


class UnifiedLLMClient:
    """Calls Hugging Face's free Inference API using meta-llama/Llama-3.1-8B-Instruct."""

    def __init__(self):
        self.hf_token = getattr(settings, "HF_TOKEN", os.getenv("HF_TOKEN", "")).strip()
        self.hf_model = getattr(settings, "HF_MODEL", "meta-llama/Llama-3.1-8B-Instruct").strip()
        self.hf_fallbacks: List[str] = getattr(settings, "HF_FALLBACK_MODELS", [])

    def generate(
        self,
        prompt: str,
        system_prompt: str = "You are a helpful expert assistant.",
        temperature: float = 0.3,
        max_tokens: int = 1800,
    ) -> LLMResponse:
        if not self.hf_token:
            return LLMResponse(
                text="",
                provider="huggingface",
                model=self.hf_model,
                used_fallback=True,
                error="HF_TOKEN is not set; using offline fallback.",
            )

        models_to_try = [self.hf_model] + [m for m in self.hf_fallbacks if m != self.hf_model]
        last_error = ""

        # 1. huggingface_hub InferenceClient
        try:
            from huggingface_hub import InferenceClient

            for model_id in models_to_try:
                try:
                    client = InferenceClient(token=self.hf_token)
                    completion = client.chat_completion(
                        model=model_id,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": prompt},
                        ],
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                    content = completion.choices[0].message.content
                    if content:
                        return LLMResponse(text=content, provider="huggingface", model=model_id)
                except Exception as exc:
                    last_error = str(exc)
                    logger.warning("HF InferenceClient failed for %s: %s", model_id, exc)
        except ImportError:
            last_error = "huggingface_hub not installed"

        # 2. Hugging Face Router HTTP endpoint
        headers = {"Authorization": f"Bearer {self.hf_token}", "Content-Type": "application/json"}
        for model_id in models_to_try:
            try:
                res = requests.post(
                    "https://router.huggingface.co/v1/chat/completions",
                    headers=headers,
                    json={
                        "model": model_id,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    },
                    timeout=45,
                )
                if res.status_code == 200:
                    content = res.json()["choices"][0]["message"]["content"]
                    if content:
                        return LLMResponse(text=content, provider="huggingface_router", model=model_id)
                last_error = f"HTTP {res.status_code}"
            except Exception as exc:
                last_error = str(exc)

        return LLMResponse(
            text="",
            provider="huggingface_fallback",
            model=self.hf_model,
            used_fallback=True,
            error=last_error,
        )
