from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import httpx

from autoresearch.config import Settings


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    provider: str
    raw: dict[str, Any]


@dataclass(frozen=True)
class LLMJsonResult:
    data: dict[str, Any]
    model: str
    provider: str
    receipts: list[dict[str, Any]]


class LLMService:
    """Optional OpenAI-compatible boundary. Secrets remain inside Settings."""

    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def available(self) -> bool:
        return self.settings.llm_configured

    def complete(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> LLMResult | None:
        if not self.available:
            return None
        assert self.settings.llm_base_url
        assert self.settings.llm_model
        assert self.settings.llm_api_key

        endpoint = self.settings.llm_base_url.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key.get_secret_value()}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.settings.llm_model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
            response = client.post(endpoint, headers=headers, json=payload)
            response.raise_for_status()
            raw = response.json()
        text = raw["choices"][0]["message"]["content"]
        return LLMResult(
            text=text,
            model=self.settings.llm_model,
            provider=self.settings.llm_provider,
            raw={"id": raw.get("id"), "usage": raw.get("usage", {})},
        )

    @staticmethod
    def _parse_json_object(text: str) -> dict[str, Any]:
        candidates = [text.strip()]
        stripped = text.strip()
        if stripped.startswith("```") and stripped.endswith("```"):
            lines = stripped.splitlines()
            candidates.append("\n".join(lines[1:-1]).strip())
        first = stripped.find("{")
        last = stripped.rfind("}")
        if first >= 0 and last > first:
            candidates.append(stripped[first : last + 1])
        for candidate in candidates:
            try:
                value = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
        raise ValueError("model response did not contain one valid JSON object")

    def complete_json_result(self, *, system: str, user: str) -> LLMJsonResult | None:
        first = self.complete(system=system, user=user, json_mode=True)
        if first is None:
            return None
        receipts = [first.raw]
        try:
            data = self._parse_json_object(first.text)
            final = first
        except ValueError:
            final = self.complete(
                system=(
                    system
                    + "\nReturn exactly one valid JSON object. Do not use Markdown fences or "
                    "text outside the JSON object."
                ),
                user=user,
                temperature=0.1,
                json_mode=True,
            )
            if final is None:
                return None
            receipts.append(final.raw)
            data = self._parse_json_object(final.text)
        return LLMJsonResult(
            data=data,
            model=final.model,
            provider=final.provider,
            receipts=receipts,
        )

    def complete_json(self, *, system: str, user: str) -> dict[str, Any] | None:
        result = self.complete_json_result(system=system, user=user)
        return result.data if result else None
