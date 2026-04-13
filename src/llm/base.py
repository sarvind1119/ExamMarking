from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Abstract interface for LLM providers."""

    @abstractmethod
    def complete(self, prompt: str, system: str = "", temperature: float = 0) -> str:
        """Send a text prompt and return the completion string."""
        ...

    @abstractmethod
    def complete_with_image(self, prompt: str, image_b64: str, mime_type: str = "image/png", temperature: float = 0) -> str:
        """Send a prompt with a base64-encoded image and return the completion string."""
        ...

    @staticmethod
    def extract_json(text: str) -> dict:
        """Extract a JSON object from an LLM response that may contain extra text."""
        # Try direct parse first
        text = text.strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Strip markdown code fences
        fenced = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
        if fenced:
            try:
                return json.loads(fenced.group(1).strip())
            except json.JSONDecodeError:
                pass

        # Find first { ... } block
        brace_match = re.search(r"\{.*\}", text, re.DOTALL)
        if brace_match:
            try:
                return json.loads(brace_match.group(0))
            except json.JSONDecodeError:
                pass

        raise ValueError(f"Could not extract JSON from LLM response: {text[:200]}")
