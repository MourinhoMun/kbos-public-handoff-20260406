from __future__ import annotations

import os
from dataclasses import dataclass

import httpx


@dataclass
class OpenAIChatConfig:
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 120.0


class OpenAIChatClient:
    def __init__(self, cfg: OpenAIChatConfig):
        self.cfg = cfg

    @staticmethod
    def from_env(base_url_env: str, api_key_env: str, model: str, timeout_seconds: float = 120.0) -> "OpenAIChatClient":
        base_url = os.environ.get(base_url_env, "").strip()
        api_key = os.environ.get(api_key_env, "").strip()
        if not base_url:
            raise RuntimeError(f"Missing env: {base_url_env}")
        if not api_key:
            raise RuntimeError(f"Missing env: {api_key_env}")
        if not model:
            raise RuntimeError("Missing model name")
        return OpenAIChatClient(OpenAIChatConfig(base_url=base_url, api_key=api_key, model=model, timeout_seconds=timeout_seconds))

    def complete_markdown(self, *, system: str, user: str, temperature: float = 0.2) -> str:
        url = self.cfg.base_url.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.cfg.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.cfg.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }

        with httpx.Client(timeout=self.cfg.timeout_seconds) as client:
            r = client.post(url, headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()

        # OpenAI-compatible Chat Completions.
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("No choices in response")

        msg = (choices[0] or {}).get("message") or {}
        content = msg.get("content")
        if not content or not isinstance(content, str):
            raise RuntimeError("Empty content in response")
        return content.strip() + "\n"
