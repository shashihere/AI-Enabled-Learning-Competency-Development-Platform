"""Unified LLM client prioritizing Hugging Face free Serverless Inference API."""
import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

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
    """Common interface for Hugging Face Inference API, local HF transformers, and Ollama."""

    def __init__(self):
        self.provider = getattr(settings, "AI_PROVIDER", os.getenv("AI_PROVIDER", "huggingface")).lower()
        self.hf_token = getattr(settings, "HF_TOKEN", os.getenv("HF_TOKEN", "")).strip()
        self.hf_model = getattr(settings, "HF_MODEL", os.getenv("HF_MODEL", "meta-llama/Llama-3.1-8B-Instruct")).strip()
        self.hf_fallbacks = getattr(settings, "HF_FALLBACK_MODELS", [])
        self.ollama_url = getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
        self.ollama_model = getattr(settings, "OLLAMA_MODEL", "gemma2:2b")

    def generate(
        self,
        prompt: str,
        system_prompt: str = "You are a helpful expert assistant.",
        temperature: float = 0.3,
        max_tokens: int = 1800,
    ) -> LLMResponse:
        if self.provider == "mock":
            return LLMResponse(text="", provider="mock", model="heuristic", used_fallback=True)

        if self.provider == "ollama":
            resp = self._call_ollama(prompt, system_prompt, temperature)
            if resp.text:
                return resp

        if self.provider == "huggingface_local":
            resp = self._call_huggingface_local(prompt, system_prompt, temperature, max_tokens)
            if resp.text:
                return resp

        # Default & primary: Hugging Face Free Inference API / Router
        if self.provider in ("huggingface", "hf", "huggingface_local", "ollama"):
            resp = self._call_huggingface_api(prompt, system_prompt, temperature, max_tokens)
            if resp.text:
                return resp
            return LLMResponse(
                text="",
                provider="huggingface_fallback",
                model=self.hf_model,
                used_fallback=True,
                error=resp.error,
            )

        return LLMResponse(text="", provider="heuristic", model="offline", used_fallback=True)

    def _call_huggingface_api(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> LLMResponse:
        if not self.hf_token:
            return LLMResponse(
                text="",
                provider="huggingface",
                model=self.hf_model,
                used_fallback=True,
                error="HF_TOKEN is not configured; using grounded offline fallback.",
            )

        models_to_try: List[str] = [self.hf_model] + [m for m in self.hf_fallbacks if m != self.hf_model]
        last_error = ""

        # 1. Try Hugging Face InferenceClient (supports free Inference Providers)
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

        # 2. Fallback to HF Router OpenAI-compatible HTTP endpoint
        headers = {
            "Authorization": f"Bearer {self.hf_token}",
            "Content-Type": "application/json",
        }
        for model_id in models_to_try:
            try:
                payload: Dict[str, Any] = {
                    "model": model_id,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                res = requests.post(
                    "https://router.huggingface.co/v1/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=45,
                )
                if res.status_code == 200:
                    data = res.json()
                    content = data["choices"][0]["message"]["content"]
                    if content:
                        return LLMResponse(text=content, provider="huggingface_router", model=model_id)
                last_error = f"HTTP {res.status_code}: {res.text[:200]}"
            except Exception as exc:
                last_error = str(exc)
                logger.warning("HF router failed for %s: %s", model_id, exc)

        return LLMResponse(
            text="",
            provider="huggingface",
            model=self.hf_model,
            used_fallback=True,
            error=last_error,
        )

    def _call_huggingface_local(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> LLMResponse:
        try:
            from transformers import pipeline

            pipe = pipeline("text-generation", model=self.hf_model)
            full_prompt = f"{system_prompt}\n\n{prompt}"
            outputs = pipe(
                full_prompt,
                max_new_tokens=min(max_tokens, 1024),
                do_sample=temperature > 0,
                temperature=max(temperature, 0.01),
            )
            generated = outputs[0]["generated_text"]
            if generated.startswith(full_prompt):
                generated = generated[len(full_prompt):].strip()
            return LLMResponse(text=generated, provider="huggingface_local", model=self.hf_model)
        except Exception as exc:
            logger.warning("Local Hugging Face transformers failed: %s", exc)
            return LLMResponse(text="", provider="huggingface_local", model=self.hf_model, error=str(exc))

    def _call_ollama(self, prompt: str, system_prompt: str, temperature: float) -> LLMResponse:
        try:
            res = requests.post(
                f"{self.ollama_url}/api/chat",
                json={
                    "model": self.ollama_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                    "options": {"temperature": temperature},
                },
                timeout=60,
            )
            if res.status_code == 200:
                content = res.json().get("message", {}).get("content", "")
                if content:
                    return LLMResponse(text=content, provider="ollama", model=self.ollama_model)
            return LLMResponse(text="", provider="ollama", model=self.ollama_model, error=res.text[:200])
        except Exception as exc:
            return LLMResponse(text="", provider="ollama", model=self.ollama_model, error=str(exc))
