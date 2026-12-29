"""Text-only provider boundary; no database or file access."""

from collections import deque
from typing import Protocol


class TextProvider(Protocol):
    def generate(self, prompt: str) -> str: ...


class MockLLM:
    """Scripted test double. Each call consumes one response or exception."""

    def __init__(self, *responses):
        self.responses = deque(responses)
        self.prompts = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if not self.responses:
            raise AssertionError("Unexpected provider call")
        response = self.responses.popleft()
        if isinstance(response, Exception):
            raise response
        return response


class UnavailableProvider:
    def generate(self, prompt: str) -> str:
        raise ConnectionError("No provider configured")
