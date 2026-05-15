"""
llm_client.py — Client LLM local (LM Studio, API OpenAI-compatible)
STI Sudoku — DIC9340
"""
from __future__ import annotations
import os
import json
import httpx


class LLMClient:
    async def complete(self, system: str, user: str, max_tokens: int = 180) -> str:
        raise NotImplementedError


class LMStudioClient(LLMClient):
    """
    Client LM Studio avec :
    - température basse (0.3) → réponses stables et fiables sur Gemma 4B
    - timeout 60s (suffit avec max_tokens=180)
    - stream optionnel pour le futur frontend SSE
    """

    def __init__(
        self,
        base_url: str = "http://localhost:1234/v1",
        model: str = "local-model",
    ):
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._model = model

    async def complete(self, system: str, user: str, max_tokens: int = 180) -> str:
        payload = {
            "model": self._model,
            "max_tokens": max_tokens,
            "temperature": 0.3,          # ← stabilise Gemma 4B
            "top_p": 0.9,
            "stream": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        async with httpx.AsyncClient(timeout=60.0) as http:
            resp = await http.post(self._url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    async def stream(self, system: str, user: str, max_tokens: int = 180):
        payload = {
            "model": self._model,
            "max_tokens": max_tokens,
            "temperature": 0.3,
            "top_p": 0.9,
            "stream": True,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        async with httpx.AsyncClient(timeout=60.0) as http:
            async with http.stream("POST", self._url, json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        delta = chunk["choices"][0].get("delta", {}).get("content", "")
                        if delta:
                            yield delta
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue


def build_llm_client() -> LLMClient:
    return LMStudioClient(
        base_url=os.getenv("LM_STUDIO_URL", "http://localhost:1234/v1"),
        model=os.getenv("LM_STUDIO_MODEL", "local-model"),
    )
